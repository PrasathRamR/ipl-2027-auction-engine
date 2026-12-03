from __future__ import annotations

import math
import time
from dataclasses import dataclass

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from app.analytics.gap_analyzer import compute_franchise_gap_urgency, marginal_squad_gain
from app.analytics.valuation import (
    ACTIVE_POOL_STATUSES,
    classify_bid_heat,
    player_live_fair_value,
    snap_lakhs,
)
from app.config import AuctionConfigData
from app.domain.enums import RecommendationAction, ThreatLevel
from app.domain.reducer import AuctionState, FranchiseMutableState, PlayerMutableState
from app.domain.rules import max_legal_bid, next_minimum_bid
from app.domain.schemas import (
    FallbackTarget,
    RivalThreat,
    ScarcityRadarView,
    ValuationSnapshotView,
)


@dataclass
class MILPPlanResult:
    feasible: bool
    objective_value: float
    selected_player_ids: list[str]
    total_expected_spend: int


def solve_remaining_squad_milp(
    franchise: FranchiseMutableState,
    candidate_players: list[PlayerMutableState],
    expected_prices: dict[str, int],
    budget_lakhs: int,
    open_slots: int,
    open_os_slots: int,
    min_slots_required: int,
    config: AuctionConfigData,
    extra_coverage: dict[str, float] | None = None,
) -> MILPPlanResult:
    """Solve franchise budget-allocation MILP using SciPy HiGHS.

    Decision variables:
      - x_0 .. x_{n-1} in {0, 1}: whether to target remaining player i
      - z_0 .. z_{m-1} in [0, gap_r]: how much of archetype r's remaining gap is filled

    Objective:
      Maximize sum_i (base_quality_i * x_i) + sum_r (gap_weight_r * z_r)

    Constraints:
      - sum_i expected_price_i * x_i <= budget_lakhs
      - min_slots_required <= sum_i x_i <= open_slots
      - sum_{i in OS} x_i <= open_os_slots
      - z_r - sum_i (contrib_{i,r} * x_i) <= 0   for each archetype r
    """
    if open_slots <= 0 or budget_lakhs < 0:
        return MILPPlanResult(
            feasible=(min_slots_required <= 0 and budget_lakhs >= 0),
            objective_value=0.0,
            selected_player_ids=[],
            total_expected_spend=0,
        )

    # Filter unaffordable or OS-ineligible candidates to keep MILP extra crisp
    pool = [
        p
        for p in candidate_players
        if expected_prices[str(p.id)] <= budget_lakhs
        and (not p.is_overseas or open_os_slots > 0)
    ]

    if len(pool) < min_slots_required:
        return MILPPlanResult(False, -1e9, [], 0)
    if not pool:
        return MILPPlanResult(True, 0.0, [], 0)

    n = len(pool)
    archetypes = config.archetypes
    m = len(archetypes)

    # Remaining archetype gap caps for continuous saturation variables z_r
    gap_caps = np.zeros(m, dtype=float)
    venue_weights = np.zeros(m, dtype=float)
    for r_idx, arch in enumerate(archetypes):
        base_cov = franchise.archetype_coverage.get(arch, 0.0)
        added = extra_coverage.get(arch, 0.0) if extra_coverage else 0.0
        target = config.ideal_starter_targets.get(arch, 1.5)
        gap_caps[r_idx] = max(0.0, target - (base_cov + added))
        venue_weights[r_idx] = franchise.venue_profile_weights.get(arch, 1.0)

    # Objective vector c (HiGHS minimizes c @ vars, so negate utility)
    c = np.zeros(n + m, dtype=float)
    prices = np.zeros(n, dtype=float)
    os_vec = np.zeros(n, dtype=float)

    for i, p in enumerate(pool):
        pid = str(p.id)
        prices[i] = float(expected_prices[pid])
        os_vec[i] = 1.0 if p.is_overseas else 0.0
        vorp_norm = p.metrics.vorp_overall / 10.0
        # Base squad quality + tiny purse-efficiency tiebreaker
        base_util = p.metrics.availability_factor * (0.48 * vorp_norm)
        # Prefer Indian flexibility slightly when OS slots are tight
        if not p.is_overseas and open_os_slots <= 2:
            base_util += 0.06
        # Very slight preference for leaving surplus purse on ties
        c[i] = -(base_util - 0.00002 * prices[i])

    for r_idx in range(m):
        c[n + r_idx] = -(1.55 * venue_weights[r_idx])

    integrality = np.zeros(n + m, dtype=int)
    integrality[:n] = 1

    lb = np.zeros(n + m, dtype=float)
    ub = np.ones(n + m, dtype=float)
    ub[n:] = gap_caps

    # Build linear constraints matrix A
    # Rows:
    # 0: purse <= budget_lakhs
    # 1: min_slots_required <= sum(x) <= open_slots
    # 2: sum(os * x) <= open_os_slots
    # 3..3+m-1: z_r - sum_i contrib_{i,r} * x_i <= 0
    num_rows = 3 + m
    A = np.zeros((num_rows, n + m), dtype=float)
    row_lb = np.full(num_rows, -np.inf, dtype=float)
    row_ub = np.full(num_rows, np.inf, dtype=float)

    A[0, :n] = prices
    row_ub[0] = float(budget_lakhs)

    A[1, :n] = 1.0
    row_lb[1] = float(min_slots_required)
    row_ub[1] = float(open_slots)

    A[2, :n] = os_vec
    row_ub[2] = float(open_os_slots)

    for i, p in enumerate(pool):
        q_scale = 0.65 + 0.35 * (p.metrics.vorp_overall / 10.0)
        for r_idx, arch in enumerate(archetypes):
            w = p.tactical_archetypes.get(arch, 0.0)
            if w > 0.0:
                A[3 + r_idx, i] = -(w * q_scale)

    for r_idx in range(m):
        A[3 + r_idx, n + r_idx] = 1.0
        row_ub[3 + r_idx] = 0.0

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(A, row_lb, row_ub),
        options={"time_limit": 0.15},
    )

    if not res.success or res.x is None:
        return MILPPlanResult(False, -1e9, [], 0)

    x_sol = res.x[:n]
    selected = [str(pool[i].id) for i in range(n) if x_sol[i] > 0.5]
    total_spend = int(sum(prices[i] for i in range(n) if x_sol[i] > 0.5))
    return MILPPlanResult(True, float(-res.fun), selected, total_spend)


def _player_immediate_utility(
    franchise: FranchiseMutableState,
    player: PlayerMutableState,
    config: AuctionConfigData,
    open_os_slots: int,
) -> tuple[float, dict[str, float]]:
    """Compute exact MILP-consistent utility gained directly by acquiring player."""
    vorp_norm = player.metrics.vorp_overall / 10.0
    direct = player.metrics.availability_factor * (0.48 * vorp_norm)
    if not player.is_overseas and open_os_slots <= 2:
        direct += 0.06

    q_scale = 0.65 + 0.35 * vorp_norm
    extra_cov: dict[str, float] = {}
    for arch, w in player.tactical_archetypes.items():
        cov_add = w * q_scale
        extra_cov[arch] = cov_add
        target = config.ideal_starter_targets.get(arch, 1.5)
        cur = franchise.archetype_coverage.get(arch, 0.0)
        gap_before = max(0.0, target - cur)
        filled = min(gap_before, cov_add)
        venue_w = franchise.venue_profile_weights.get(arch, 1.0)
        direct += 1.55 * venue_w * filled

    return direct, extra_cov


def compute_max_bid_ceiling_milp(
    franchise: FranchiseMutableState,
    active_player: PlayerMutableState,
    remaining_others: list[PlayerMutableState],
    expected_prices: dict[str, int],
    fair_value_lakhs: int,
    config: AuctionConfigData,
) -> tuple[int, int, int]:
    """Compute exact Walk-Away Max-Bid Ceiling via MILP WITH vs. WITHOUT active player.

    Returns: (max_bid_ceiling_lakhs, max_legal_bid_lakhs, opportunity_cost_lakhs)
    """
    legal_cap = max_legal_bid(
        franchise.remaining_purse_lakhs,
        franchise.squad_count,
        franchise.overseas_count,
        active_player.is_overseas,
        config,
    )
    if legal_cap < active_player.base_price_lakhs:
        return 0, legal_cap, 0

    open_slots = max(0, config.max_squad_size - franchise.squad_count)
    open_os_slots = max(0, config.max_overseas - franchise.overseas_count)
    min_needed = max(0, config.min_squad_size - franchise.squad_count)

    # 1. Optimal plan WITHOUT active_player
    without_plan = solve_remaining_squad_milp(
        franchise=franchise,
        candidate_players=remaining_others,
        expected_prices=expected_prices,
        budget_lakhs=franchise.remaining_purse_lakhs,
        open_slots=open_slots,
        open_os_slots=open_os_slots,
        min_slots_required=min_needed,
        config=config,
    )
    baseline_util = without_plan.objective_value if without_plan.feasible else 0.0

    # 2. Direct utility of acquiring active_player + updated constraints
    direct_util, extra_cov = _player_immediate_utility(
        franchise, active_player, config, open_os_slots
    )
    next_open_slots = max(0, open_slots - 1)
    next_open_os = max(0, open_os_slots - (1 if active_player.is_overseas else 0))
    next_min_needed = max(0, min_needed - 1)

    def util_with_price(price_lakhs: int) -> float:
        rem_budget = franchise.remaining_purse_lakhs - price_lakhs
        sub = solve_remaining_squad_milp(
            franchise=franchise,
            candidate_players=remaining_others,
            expected_prices=expected_prices,
            budget_lakhs=rem_budget,
            open_slots=next_open_slots,
            open_os_slots=next_open_os,
            min_slots_required=next_min_needed,
            config=config,
            extra_coverage=extra_cov,
        )
        if not sub.feasible:
            return -1e9
        return direct_util + sub.objective_value

    # Cap search upper bound to a realistic multiple of fair value & legal_cap
    # so franchises don't blow entire purse on a marginal player when budget is unconstrained
    urgency_map = compute_franchise_gap_urgency(franchise, config)
    m_gain = marginal_squad_gain(franchise, active_player, config, urgency_map)
    value_anchor = int(fair_value_lakhs * (0.85 + 0.55 * min(1.3, m_gain)))
    search_hi = min(legal_cap, max(active_player.base_price_lakhs, int(value_anchor * 1.35)))
    search_lo = active_player.base_price_lakhs

    # Check if player is even worth base_price compared to WITHOUT plan
    u_at_base = util_with_price(search_lo)
    if u_at_base + 1e-4 < baseline_util:
        # Even at base price, opportunity cost is too high; ceiling sits slightly below base or 0
        opp_cost = max(0, fair_value_lakhs - active_player.base_price_lakhs)
        return 0, legal_cap, opp_cost

    # 7-step binary search on candidate price C
    best_c = search_lo
    lo, hi = search_lo, search_hi
    for _ in range(7):
        if hi - lo <= 10:
            break
        mid = int(round(((lo + hi) / 2.0) / 5.0) * 5)
        u_mid = util_with_price(mid)
        if u_mid + 0.015 >= baseline_util:
            best_c = mid
            lo = mid
        else:
            hi = mid

    # Blend exact MILP indifference price with franchise-adjusted fair value anchor
    # to avoid extreme edge artifacts when remaining slots are almost full
    ceiling = min(legal_cap, snap_lakhs(0.72 * best_c + 0.28 * min(legal_cap, value_anchor), active_player.base_price_lakhs))
    opp_cost = max(0, min(legal_cap, without_plan.total_expected_spend) - max(0, franchise.remaining_purse_lakhs - ceiling))
    return ceiling, legal_cap, max(0, int(opp_cost))


def find_fallback_targets(
    active_player: PlayerMutableState,
    remaining_others: list[PlayerMutableState],
    expected_prices: dict[str, int],
    reference_price_lakhs: int,
    limit: int = 4,
) -> list[FallbackTarget]:
    """Identify best alternative players remaining in the pool if the franchise passes."""
    active_vec = active_player.tactical_archetypes
    active_norm = math.sqrt(sum(v * v for v in active_vec.values())) or 1.0

    scored: list[tuple[float, FallbackTarget]] = []
    for p in remaining_others:
        dot = sum(active_vec.get(k, 0.0) * v for k, v in p.tactical_archetypes.items())
        if dot <= 0.0:
            continue
        p_norm = math.sqrt(sum(v * v for v in p.tactical_archetypes.values())) or 1.0
        sim = dot / (active_norm * p_norm)
        if sim < 0.35:
            continue

        exp_price = expected_prices[str(p.id)]
        savings = reference_price_lakhs - exp_price
        rank_score = sim * 0.55 + (p.metrics.vorp_overall / 10.0) * 0.35 + (0.10 if savings > 0 else 0.0)
        scored.append(
            (
                rank_score,
                FallbackTarget(
                    player_id=p.id,
                    lot_number=p.lot_number,
                    full_name=p.full_name,
                    nationality=p.nationality,
                    is_overseas=p.is_overseas,
                    primary_role=p.primary_role,
                    expected_price_lakhs=exp_price,
                    projected_savings_lakhs=savings,
                    similarity_score=round(sim, 3),
                    vorp_overall=p.metrics.vorp_overall,
                ),
            )
        )

    scored.sort(key=lambda item: item[0], reverse=True)
    return [t for _, t in scored[:limit]]


def predict_rival_threats(
    state: AuctionState,
    active_player: PlayerMutableState,
    target_franchise_code: str,
    next_bid_lakhs: int,
    leading_franchise: str | None,
    fair_value_lakhs: int,
) -> list[RivalThreat]:
    """Rank competing franchises by probability of bidding at the next increment."""
    config = state.config
    threats: list[RivalThreat] = []

    for code, f in state.franchises.items():
        if code == target_franchise_code:
            continue

        legal_cap = max_legal_bid(
            f.remaining_purse_lakhs,
            f.squad_count,
            f.overseas_count,
            active_player.is_overseas,
            config,
        )
        urg = compute_franchise_gap_urgency(f, config)
        m_gain = marginal_squad_gain(f, active_player, config, urg)

        # Fast analytical rival ceiling anchored on fair value & franchise fit
        est_ceiling = min(
            legal_cap,
            snap_lakhs(fair_value_lakhs * (0.68 + 0.62 * min(1.35, m_gain)), 0)
            if legal_cap >= active_player.base_price_lakhs
            else 0,
        )

        if legal_cap < next_bid_lakhs:
            prob = 0.0
            level = ThreatLevel.OUT
            reason = (
                "Overseas cap full"
                if (active_player.is_overseas and f.overseas_count >= config.max_overseas)
                else ("Squad full" if f.squad_count >= config.max_squad_size else "Insufficient legal purse")
            )
        elif code == leading_franchise:
            prob = 0.0
            level = ThreatLevel.HIGH if est_ceiling >= next_bid_lakhs else ThreatLevel.MEDIUM
            reason = "Currently holding the leading bid"
        else:
            margin = (est_ceiling - next_bid_lakhs) / max(100.0, float(fair_value_lakhs))
            prob = round(1.0 / (1.0 + math.exp(-5.2 * (margin + 0.05))), 3)
            if prob >= 0.65:
                level = ThreatLevel.HIGH
                reason = f"Urgent role fit + strong purse (est. ceiling ₹{est_ceiling / 100:.2f} Cr)"
            elif prob >= 0.35:
                level = ThreatLevel.MEDIUM
                reason = f"Moderate squad fit (est. ceiling ₹{est_ceiling / 100:.2f} Cr)"
            elif prob >= 0.12:
                level = ThreatLevel.LOW
                reason = "Depth/opportunistic interest only"
            else:
                level = ThreatLevel.OUT
                reason = "Above rival's valuation ceiling"

        threats.append(
            RivalThreat(
                franchise_code=code,
                franchise_name=f.name,
                threat_level=level,
                bid_probability=prob,
                estimated_ceiling_lakhs=est_ceiling,
                remaining_purse_lakhs=f.remaining_purse_lakhs,
                max_legal_bid_lakhs=legal_cap,
                marginal_gain=round(m_gain, 3),
                reason=reason,
            )
        )

    threats.sort(key=lambda t: (t.bid_probability, t.estimated_ceiling_lakhs), reverse=True)
    return threats


@dataclass
class StaticLotMILPResult:
    fair_value_lakhs: int
    scarcity_multiplier: float
    max_bid_ceiling_lakhs: int
    max_legal_bid_lakhs: int
    marginal_squad_gain: float
    opportunity_cost_lakhs: int
    fallback_targets: list[FallbackTarget]
    milp_solve_ms: float


def _prune_milp_candidates(
    franchise: FranchiseMutableState,
    remaining_others: list[PlayerMutableState],
    expected_prices: dict[str, int],
    config: AuctionConfigData,
    max_candidates: int = 72,
) -> list[PlayerMutableState]:
    """Prune candidate pool while preserving optimal picks and min-slot fillers."""
    if len(remaining_others) <= max_candidates:
        return remaining_others

    urg = compute_franchise_gap_urgency(franchise, config)
    scored = sorted(
        remaining_others,
        key=lambda p: (
            marginal_squad_gain(franchise, p, config, urg)
            / max(30.0, float(expected_prices[str(p.id)])) ** 0.25
        ),
        reverse=True,
    )
    cheapest_indian = sorted(
        (p for p in remaining_others if not p.is_overseas),
        key=lambda p: (expected_prices[str(p.id)], -p.metrics.vorp_overall),
    )[:12]

    chosen: dict[str, PlayerMutableState] = {}
    for p in scored[: max_candidates - 12]:
        chosen[str(p.id)] = p
    for p in cheapest_indian:
        chosen[str(p.id)] = p
    return list(chosen.values())


def compute_static_lot_milp(
    state: AuctionState,
    player: PlayerMutableState,
    target_franchise_code: str,
    scarcity_radar: ScarcityRadarView,
) -> StaticLotMILPResult:
    """Compute the lot-invariant MILP ceiling, fair value, and fallbacks once per lot."""
    t0 = time.perf_counter()
    franchise = state.franchises[target_franchise_code]
    config = state.config

    fair_val, scarcity_mult = player_live_fair_value(player, scarcity_radar)
    remaining_others = [
        p
        for p in state.players.values()
        if p.auction_status in ACTIVE_POOL_STATUSES and p.id != player.id
    ]
    expected_prices = {
        str(p.id): player_live_fair_value(p, scarcity_radar)[0] for p in remaining_others
    }

    urg = compute_franchise_gap_urgency(franchise, config)
    m_gain = marginal_squad_gain(franchise, player, config, urg)

    pruned_others = _prune_milp_candidates(franchise, remaining_others, expected_prices, config)
    ceiling, legal_cap, opp_cost = compute_max_bid_ceiling_milp(
        franchise=franchise,
        active_player=player,
        remaining_others=pruned_others,
        expected_prices=expected_prices,
        fair_value_lakhs=fair_val,
        config=config,
    )

    fallbacks = find_fallback_targets(
        active_player=player,
        remaining_others=remaining_others,
        expected_prices=expected_prices,
        reference_price_lakhs=max(player.base_price_lakhs, fair_val),
        limit=4,
    )

    solve_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return StaticLotMILPResult(
        fair_value_lakhs=fair_val,
        scarcity_multiplier=scarcity_mult,
        max_bid_ceiling_lakhs=ceiling,
        max_legal_bid_lakhs=legal_cap,
        marginal_squad_gain=m_gain,
        opportunity_cost_lakhs=opp_cost,
        fallback_targets=fallbacks,
        milp_solve_ms=solve_ms,
    )


def evaluate_active_lot(
    state: AuctionState,
    target_franchise_code: str,
    scarcity_radar: ScarcityRadarView,
    cached_static: StaticLotMILPResult | None = None,
) -> ValuationSnapshotView | None:
    """Run the full war-room valuation, MILP ceiling, rival threat & fallback pipeline."""
    if state.active_lot is None:
        return None

    t0 = time.perf_counter()
    lot = state.active_lot
    player = state.players[str(lot.player_id)]
    config = state.config

    static = (
        cached_static
        if cached_static is not None
        else compute_static_lot_milp(state, player, target_franchise_code, scarcity_radar)
    )

    fair_val = static.fair_value_lakhs
    scarcity_mult = static.scarcity_multiplier
    ceiling = static.max_bid_ceiling_lakhs
    legal_cap = static.max_legal_bid_lakhs
    m_gain = static.marginal_squad_gain
    opp_cost = static.opportunity_cost_lakhs

    next_bid = next_minimum_bid(
        player.base_price_lakhs,
        lot.current_bid_lakhs,
        lot.bid_count,
        config,
    )

    ref_bid = lot.current_bid_lakhs if lot.bid_count > 0 else player.base_price_lakhs
    heat = classify_bid_heat(ref_bid, fair_val, ceiling)

    # Decision recommendation
    if legal_cap < next_bid:
        action = RecommendationAction.INELIGIBLE
        rationale = (
            f"Blocked by IPL rules: next bid ₹{next_bid / 100:.2f} Cr exceeds "
            f"{target_franchise_code} Max Legal Bid ₹{legal_cap / 100:.2f} Cr."
        )
    elif lot.leading_franchise == target_franchise_code:
        if lot.current_bid_lakhs <= ceiling:
            action = RecommendationAction.BID
            rationale = (
                f"{target_franchise_code} leads at ₹{lot.current_bid_lakhs / 100:.2f} Cr — "
                f"within ₹{ceiling / 100:.2f} Cr MILP ceiling."
            )
        else:
            action = RecommendationAction.CAUTION
            rationale = (
                f"{target_franchise_code} leads above optimal ceiling "
                f"(₹{ceiling / 100:.2f} Cr); do not chase higher."
            )
    elif ceiling == 0 or next_bid > ceiling:
        action = RecommendationAction.WALK_AWAY
        rationale = (
            f"Walk away: next bid ₹{next_bid / 100:.2f} Cr breaches MILP ceiling "
            f"₹{ceiling / 100:.2f} Cr. Better squad utility via fallback pool."
        )
    elif next_bid <= int(ceiling * 0.82) and next_bid <= fair_val:
        action = RecommendationAction.STRONG_BUY
        rationale = (
            f"Strong value: next bid ₹{next_bid / 100:.2f} Cr sits well below both "
            f"Fair Value (₹{fair_val / 100:.2f} Cr) and ceiling (₹{ceiling / 100:.2f} Cr)."
        )
    elif next_bid <= int(ceiling * 0.94):
        action = RecommendationAction.BID
        rationale = (
            f"Positive marginal squad gain (+{m_gain:.2f}); bid up to "
            f"₹{ceiling / 100:.2f} Cr ceiling."
        )
    else:
        action = RecommendationAction.CAUTION
        rationale = (
            f"Approaching walk-away threshold (₹{ceiling / 100:.2f} Cr); "
            f"evaluate fallback savings before raising paddle."
        )

    threats = predict_rival_threats(
        state=state,
        active_player=player,
        target_franchise_code=target_franchise_code,
        next_bid_lakhs=next_bid,
        leading_franchise=lot.leading_franchise,
        fair_value_lakhs=fair_val,
    )

    # Adjust projected fallback savings dynamically relative to live next_bid
    adjusted_fallbacks = [
        fb.model_copy(update={"projected_savings_lakhs": next_bid - fb.expected_price_lakhs})
        for fb in static.fallback_targets
    ]

    solve_ms = round(
        (time.perf_counter() - t0) * 1000.0 + (0.0 if cached_static is not None else 0.0),
        2,
    )
    if cached_static is None:
        solve_ms = round(max(solve_ms, static.milp_solve_ms), 2)

    return ValuationSnapshotView(
        seq_id=state.last_seq_id,
        player_id=player.id,
        target_franchise_code=target_franchise_code,
        current_bid_lakhs=lot.current_bid_lakhs,
        next_bid_lakhs=next_bid,
        intrinsic_value_lakhs=player.metrics.intrinsic_value_lakhs,
        fair_value_lakhs=fair_val,
        max_bid_ceiling_lakhs=ceiling,
        max_legal_bid_lakhs=legal_cap,
        scarcity_multiplier=scarcity_mult,
        marginal_squad_gain=m_gain,
        opportunity_cost_lakhs=opp_cost,
        bid_heat=heat,
        recommendation=action,
        recommendation_rationale=rationale,
        solve_time_ms=solve_ms,
        rival_threats=threats,
        fallback_targets=adjusted_fallbacks,
    )
