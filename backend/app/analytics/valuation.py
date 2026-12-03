from __future__ import annotations

import math

from app.analytics.gap_analyzer import compute_franchise_gap_urgency
from app.domain.enums import AuctionStatus, BidHeat
from app.domain.reducer import AuctionState, PlayerMutableState
from app.domain.schemas import ArchetypeScarcityItem, ScarcityRadarView

ACTIVE_POOL_STATUSES = {AuctionStatus.UPCOMING, AuctionStatus.RECALLED, AuctionStatus.ON_HAMMER}


def snap_lakhs(value: float, base_floor: int = 30) -> int:
    """Round a Lakh valuation cleanly to standard 5L increments above floor."""
    snapped = int(round(value / 5.0) * 5)
    return max(base_floor, snapped)


def compute_scarcity_radar(state: AuctionState) -> ScarcityRadarView:
    """Compute real-time supply-demand scarcity and inflation across all 10 archetypes."""
    config = state.config
    remaining_players = [
        p for p in state.players.values() if p.auction_status in ACTIVE_POOL_STATUSES
    ]

    total_rem_purse = sum(f.remaining_purse_lakhs for f in state.franchises.values())
    total_open_slots = sum(
        max(0, config.max_squad_size - f.squad_count) for f in state.franchises.values()
    )
    total_open_os_slots = sum(
        max(0, config.max_overseas - f.overseas_count) for f in state.franchises.values()
    )

    # Liquidity ratio: total cash chasing the top K remaining players (K = open slots)
    sorted_intrinsic = sorted(
        (p.metrics.intrinsic_value_lakhs for p in remaining_players), reverse=True
    )
    top_k_value = sum(sorted_intrinsic[: max(1, total_open_slots)])
    raw_liquidity = total_rem_purse / max(500, top_k_value)
    liquidity_ratio = round(min(1.65, max(0.65, raw_liquidity)), 3)

    # Precompute team urgencies and discretionary purses
    team_urgencies: dict[str, dict[str, float]] = {}
    team_discretionary: dict[str, float] = {}
    for code, f in state.franchises.items():
        team_urgencies[code] = compute_franchise_gap_urgency(f, config)
        min_needed = max(0, config.min_squad_size - f.squad_count)
        reserve = min_needed * config.min_base_price_lakhs
        disc = max(0, f.remaining_purse_lakhs - reserve) if f.squad_count < config.max_squad_size else 0
        team_discretionary[code] = disc / 1000.0  # Normalized in ₹10 Cr units

    archetype_items: list[ArchetypeScarcityItem] = []
    for arch in config.archetypes:
        arch_players = [p for p in remaining_players if p.tactical_archetypes.get(arch, 0.0) >= 0.35]
        rem_ind = sum(1 for p in arch_players if not p.is_overseas)
        rem_os = sum(1 for p in arch_players if p.is_overseas)

        # Quality-weighted supply (weighted heavily toward IPL starter-grade VORP >= 5.5)
        quality_supply = sum(
            p.tactical_archetypes[arch] * ((p.metrics.vorp_overall / 10.0) ** 1.35)
            for p in arch_players
        )

        # Demand pressure weighted by each franchise's urgency and discretionary purse
        team_pressures: list[tuple[str, float]] = []
        for code in state.franchises:
            pressure = team_urgencies[code].get(arch, 0.0) * (0.4 + 0.6 * team_discretionary[code])
            if state.franchises[code].squad_count < config.max_squad_size:
                team_pressures.append((code, pressure))
        demand_pressure = sum(p for _, p in team_pressures)

        # Scarcity index & smooth bounded inflation multiplier
        scarcity_index = demand_pressure / max(0.6, quality_supply)
        # Centered around ~0.9–1.0 baseline; spikes sharply as top quality supply drains
        inflation = 0.85 + 0.55 * math.tanh(scarcity_index * 0.72)
        inflation = round(min(1.85, max(0.75, inflation * (0.78 + 0.22 * liquidity_ratio))), 3)

        neediest = [
            code
            for code, _ in sorted(team_pressures, key=lambda kv: kv[1], reverse=True)[:3]
            if team_urgencies[code].get(arch, 0.0) >= 0.25
        ]

        archetype_items.append(
            ArchetypeScarcityItem(
                archetype=arch,
                remaining_total=len(arch_players),
                remaining_indian=rem_ind,
                remaining_overseas=rem_os,
                quality_supply=round(quality_supply, 2),
                demand_pressure=round(demand_pressure, 2),
                scarcity_index=round(scarcity_index, 3),
                inflation_multiplier=inflation,
                neediest_franchises=neediest,
            )
        )

    return ScarcityRadarView(
        seq_id=state.last_seq_id,
        liquidity_ratio=liquidity_ratio,
        total_remaining_purse_lakhs=total_rem_purse,
        total_open_slots=total_open_slots,
        total_open_overseas_slots=total_open_os_slots,
        remaining_players=len(remaining_players),
        archetypes=archetype_items,
    )


def player_live_fair_value(
    player: PlayerMutableState,
    scarcity_radar: ScarcityRadarView,
) -> tuple[int, float]:
    """Compute inflation-adjusted fair market value (in Lakhs) and scarcity multiplier."""
    mult_map = {item.archetype: item.inflation_multiplier for item in scarcity_radar.archetypes}

    weight_sum = 0.0
    weighted_mult = 0.0
    for arch, w in player.tactical_archetypes.items():
        weighted_mult += w * mult_map.get(arch, 1.0)
        weight_sum += w

    scarcity_mult = (weighted_mult / weight_sum) if weight_sum > 0 else 1.0

    # Slight extra premium for Indian players when global overseas slots are tight
    if not player.is_overseas and scarcity_radar.total_open_overseas_slots <= 8:
        scarcity_mult *= 1.08

    scarcity_mult = round(min(1.95, max(0.75, scarcity_mult)), 3)
    fair_val = snap_lakhs(player.metrics.intrinsic_value_lakhs * scarcity_mult, player.base_price_lakhs)
    return fair_val, scarcity_mult


def classify_bid_heat(
    bid_lakhs: int,
    fair_value_lakhs: int,
    max_bid_ceiling_lakhs: int,
) -> BidHeat:
    if bid_lakhs <= 0:
        return BidHeat.UNDERVALUED
    ratio = bid_lakhs / max(30, fair_value_lakhs)
    if ratio <= 0.72:
        return BidHeat.STEAL
    if ratio <= 0.92:
        return BidHeat.UNDERVALUED
    if ratio <= 1.12 and (max_bid_ceiling_lakhs == 0 or bid_lakhs <= max_bid_ceiling_lakhs):
        return BidHeat.FAIR
    if ratio <= 1.32:
        return BidHeat.STRETCH
    return BidHeat.OVERPAY
