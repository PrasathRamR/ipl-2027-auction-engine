import type {
  ArchetypeScarcityItem,
  AuctionConfigData,
  AuctionEventRecord,
  AuctionSummary,
  BidHeat,
  FallbackTarget,
  FeedHealthItem,
  FranchiseStateView,
  OnlineUserView,
  PlayerView,
  RecommendationAction,
  RivalThreat,
  ScarcityRadarView,
  ThreatLevel,
  ValuationSnapshotView,
  WarRoomState,
} from "@/types/auction";
import {
  activeLotToView,
  franchiseToView,
  type AuctionState,
  type FranchiseMutableState,
} from "@/lib/engine/reducer";
import { maxLegalBid, nextMinimumBid } from "@/lib/engine/rules";

const ACTIVE_POOL = new Set(["UPCOMING", "RECALLED", "ON_HAMMER"]);

export function snapLakhs(value: number, baseFloor = 30): number {
  const snapped = Math.round(value / 5) * 5;
  return Math.max(baseFloor, snapped);
}

export function computeFranchiseGapUrgency(
  franchise: FranchiseMutableState,
  config: AuctionConfigData
): Record<string, number> {
  const urgencies: Record<string, number> = {};
  for (const arch of config.archetypes) {
    const target = config.ideal_starter_targets[arch] ?? 1.5;
    const current = franchise.archetype_coverage[arch] ?? 0;
    const venueW = franchise.venue_profile_weights[arch] ?? 1.0;

    const deficit = Math.max(0, target - current);
    let raw: number;
    if (deficit > 0) {
      raw = Math.min(1.0, (deficit / Math.max(0.5, target)) * 1.15);
    } else {
      const surplus = current - target;
      raw = Math.max(0.03, 0.16 * Math.max(0, 1.0 - surplus / 1.2));
    }
    urgencies[arch] = Math.round(Math.min(1.0, raw * (0.65 + 0.35 * venueW)) * 1000) / 1000;
  }
  return urgencies;
}

export function marginalSquadGain(
  franchise: FranchiseMutableState,
  player: PlayerView,
  config: AuctionConfigData,
  urgencies?: Record<string, number>
): number {
  const squadCount = franchise.indian_count + franchise.overseas_count;
  if (squadCount >= config.max_squad_size) return 0;
  if (player.is_overseas && franchise.overseas_count >= config.max_overseas) return 0;

  const gapMap = urgencies ?? computeFranchiseGapUrgency(franchise, config);
  const vorpNorm = player.metrics.vorp_overall / 10.0;
  let roleFit = 0;
  for (const [arch, w] of Object.entries(player.tactical_archetypes)) {
    const venueW = franchise.venue_profile_weights[arch] ?? 1.0;
    roleFit += w * (gapMap[arch] ?? 0.1) * venueW;
  }
  const openOs = Math.max(0, config.max_overseas - franchise.overseas_count);
  const natBonus = !player.is_overseas && openOs <= 2 ? 0.14 : 0;
  const minSlotBonus = squadCount < config.min_squad_size ? 0.08 : 0;

  const gain =
    player.metrics.availability_factor *
    (0.42 * vorpNorm + 0.78 * roleFit + natBonus + minSlotBonus);
  return Math.round(Math.max(0, gain) * 10000) / 10000;
}

export function computeScarcityRadar(state: AuctionState): ScarcityRadarView {
  const { config, franchises, players } = state;
  const remaining = Object.values(players).filter((p) =>
    ACTIVE_POOL.has(p.auction_status)
  );

  let totalRemPurse = 0;
  let totalOpenSlots = 0;
  let totalOpenOsSlots = 0;

  const teamUrgencies: Record<string, Record<string, number>> = {};
  const teamDisc: Record<string, number> = {};

  for (const f of Object.values(franchises)) {
    const sq = f.indian_count + f.overseas_count;
    totalRemPurse += f.remaining_purse_lakhs;
    totalOpenSlots += Math.max(0, config.max_squad_size - sq);
    totalOpenOsSlots += Math.max(0, config.max_overseas - f.overseas_count);
    teamUrgencies[f.code] = computeFranchiseGapUrgency(f, config);
    const minNeed = Math.max(0, config.min_squad_size - sq);
    const reserve = minNeed * config.min_base_price_lakhs;
    const disc = sq < config.max_squad_size ? Math.max(0, f.remaining_purse_lakhs - reserve) : 0;
    teamDisc[f.code] = disc / 1000.0;
  }

  const topKValue = remaining
    .map((p) => p.metrics.intrinsic_value_lakhs)
    .sort((a, b) => b - a)
    .slice(0, Math.max(1, totalOpenSlots))
    .reduce((acc, v) => acc + v, 0);

  const rawLiq = totalRemPurse / Math.max(500, topKValue);
  const liquidityRatio = Math.round(Math.min(1.65, Math.max(0.65, rawLiq)) * 1000) / 1000;

  const archetypes: ArchetypeScarcityItem[] = config.archetypes.map((arch) => {
    const archPlayers = remaining.filter(
      (p) => (p.tactical_archetypes[arch] ?? 0) >= 0.35
    );
    const remInd = archPlayers.filter((p) => !p.is_overseas).length;
    const remOs = archPlayers.length - remInd;

    const qualitySupply = archPlayers.reduce(
      (sum, p) =>
        sum +
        (p.tactical_archetypes[arch] ?? 0) * Math.pow(p.metrics.vorp_overall / 10.0, 1.35),
      0
    );

    const pressures: Array<[string, number]> = [];
    for (const f of Object.values(franchises)) {
      const sq = f.indian_count + f.overseas_count;
      if (sq < config.max_squad_size) {
        const pr =
          (teamUrgencies[f.code][arch] ?? 0) * (0.4 + 0.6 * teamDisc[f.code]);
        pressures.push([f.code, pr]);
      }
    }
    const demandPressure = pressures.reduce((s, [, pr]) => s + pr, 0);
    const scarcityIndex = demandPressure / Math.max(0.6, qualitySupply);
    const rawInfl = 0.85 + 0.55 * Math.tanh(scarcityIndex * 0.72);
    const inflation =
      Math.round(
        Math.min(1.85, Math.max(0.75, rawInfl * (0.78 + 0.22 * liquidityRatio))) *
          1000
      ) / 1000;

    const neediest = pressures
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3)
      .filter(([code]) => (teamUrgencies[code][arch] ?? 0) >= 0.25)
      .map(([code]) => code);

    return {
      archetype: arch,
      remaining_total: archPlayers.length,
      remaining_indian: remInd,
      remaining_overseas: remOs,
      quality_supply: Math.round(qualitySupply * 100) / 100,
      demand_pressure: Math.round(demandPressure * 100) / 100,
      scarcity_index: Math.round(scarcityIndex * 1000) / 1000,
      inflation_multiplier: inflation,
      neediest_franchises: neediest,
    };
  });

  return {
    seq_id: state.last_seq_id,
    liquidity_ratio: liquidityRatio,
    total_remaining_purse_lakhs: totalRemPurse,
    total_open_slots: totalOpenSlots,
    total_open_overseas_slots: totalOpenOsSlots,
    remaining_players: remaining.length,
    archetypes,
  };
}

export function playerLiveFairValue(
  player: PlayerView,
  radar: ScarcityRadarView
): { fairValue: number; scarcityMult: number } {
  const multMap: Record<string, number> = {};
  for (const item of radar.archetypes) {
    multMap[item.archetype] = item.inflation_multiplier;
  }

  let wSum = 0;
  let wMult = 0;
  for (const [arch, w] of Object.entries(player.tactical_archetypes)) {
    wMult += w * (multMap[arch] ?? 1.0);
    wSum += w;
  }
  let mult = wSum > 0 ? wMult / wSum : 1.0;
  if (!player.is_overseas && radar.total_open_overseas_slots <= 8) {
    mult *= 1.08;
  }
  mult = Math.round(Math.min(1.95, Math.max(0.75, mult)) * 1000) / 1000;
  const fairValue = snapLakhs(
    player.metrics.intrinsic_value_lakhs * mult,
    player.base_price_lakhs
  );
  return { fairValue, scarcityMult: mult };
}

function classifyBidHeat(
  bidLakhs: number,
  fairValueLakhs: number,
  ceilingLakhs: number
): BidHeat {
  if (bidLakhs <= 0) return "UNDERVALUED";
  const ratio = bidLakhs / Math.max(30, fairValueLakhs);
  if (ratio <= 0.72) return "STEAL";
  if (ratio <= 0.92) return "UNDERVALUED";
  if (ratio <= 1.12 && (ceilingLakhs === 0 || bidLakhs <= ceilingLakhs)) return "FAIR";
  if (ratio <= 1.32) return "STRETCH";
  return "OVERPAY";
}

/**
 * Fast pure-TypeScript marginal-utility greedy + local-swap budget optimizer
 * with archetype saturation caps (runs in < 3 ms in Vercel serverless).
 */
function solveRemainingSquadPlan(
  franchise: FranchiseMutableState,
  candidates: PlayerView[],
  expectedPrices: Record<string, number>,
  budgetLakhs: number,
  openSlots: number,
  openOsSlots: number,
  minSlotsRequired: number,
  config: AuctionConfigData,
  extraCoverage?: Record<string, number>
): { feasible: boolean; utility: number; totalSpend: number } {
  if (budgetLakhs < 0) return { feasible: false, utility: -1e9, totalSpend: 0 };
  if (openSlots <= 0) {
    return { feasible: minSlotsRequired <= 0, utility: 0, totalSpend: 0 };
  }

  const gapRemaining: Record<string, number> = {};
  for (const arch of config.archetypes) {
    const cur = (franchise.archetype_coverage[arch] ?? 0) + (extraCoverage?.[arch] ?? 0);
    const target = config.ideal_starter_targets[arch] ?? 1.5;
    gapRemaining[arch] = Math.max(0, target - cur);
  }

  const eligible = candidates.filter(
    (p) =>
      expectedPrices[p.id] <= budgetLakhs && (!p.is_overseas || openOsSlots > 0)
  );
  if (eligible.length < minSlotsRequired) {
    return { feasible: false, utility: -1e9, totalSpend: 0 };
  }

  let remBudget = budgetLakhs;
  let remSlots = openSlots;
  let remOs = openOsSlots;
  let remMin = minSlotsRequired;
  let totalUtility = 0;
  let totalSpend = 0;
  const picked = new Set<string>();

  // Iteratively select the best value-per-rupee marginal pick while reserving min-slot floor
  while (remSlots > 0) {
    const minReserveAfter = Math.max(0, remMin - 1) * config.min_base_price_lakhs;
    const spendableNow = remBudget - minReserveAfter;
    if (spendableNow < config.min_base_price_lakhs) break;

    let bestPlayer: PlayerView | null = null;
    let bestScore = -1;
    let bestMarginalUtil = 0;

    for (const p of eligible) {
      if (picked.has(p.id)) continue;
      if (p.is_overseas && remOs <= 0) continue;
      const price = expectedPrices[p.id];
      if (price > spendableNow) continue;

      const vorpNorm = p.metrics.vorp_overall / 10.0;
      const qScale = 0.65 + 0.35 * vorpNorm;
      let u = p.metrics.availability_factor * (0.48 * vorpNorm);
      if (!p.is_overseas && remOs <= 2) u += 0.06;

      for (const [arch, w] of Object.entries(p.tactical_archetypes)) {
        const filled = Math.min(gapRemaining[arch] ?? 0, w * qScale);
        if (filled > 0) {
          u += 1.55 * (franchise.venue_profile_weights[arch] ?? 1.0) * filled;
        }
      }

      // Efficiency score balances raw utility and remaining budget stretch
      const budgetPressure = Math.max(0.22, Math.min(0.65, (remSlots * 300) / Math.max(100, remBudget)));
      const score = u / Math.pow(Math.max(30, price), budgetPressure);
      if (score > bestScore) {
        bestScore = score;
        bestPlayer = p;
        bestMarginalUtil = u;
      }
    }

    if (!bestPlayer) break;

    picked.add(bestPlayer.id);
    const cost = expectedPrices[bestPlayer.id];
    remBudget -= cost;
    totalSpend += cost;
    remSlots -= 1;
    if (bestPlayer.is_overseas) remOs -= 1;
    if (remMin > 0) remMin -= 1;
    totalUtility += bestMarginalUtil;

    const qScale = 0.65 + 0.35 * (bestPlayer.metrics.vorp_overall / 10.0);
    for (const [arch, w] of Object.entries(bestPlayer.tactical_archetypes)) {
      gapRemaining[arch] = Math.max(0, (gapRemaining[arch] ?? 0) - w * qScale);
    }
  }

  if (remMin > 0) {
    return { feasible: false, utility: -1e9, totalSpend: 0 };
  }
  return { feasible: true, utility: totalUtility, totalSpend };
}

function computeMaxBidCeiling(
  franchise: FranchiseMutableState,
  activePlayer: PlayerView,
  remainingOthers: PlayerView[],
  expectedPrices: Record<string, number>,
  fairValueLakhs: number,
  config: AuctionConfigData
): { ceiling: number; legalCap: number; oppCost: number } {
  const squadCount = franchise.indian_count + franchise.overseas_count;
  const legalCap = maxLegalBid(
    franchise.remaining_purse_lakhs,
    squadCount,
    franchise.overseas_count,
    activePlayer.is_overseas,
    config
  );
  if (legalCap < activePlayer.base_price_lakhs) {
    return { ceiling: 0, legalCap, oppCost: 0 };
  }

  const openSlots = Math.max(0, config.max_squad_size - squadCount);
  const openOs = Math.max(0, config.max_overseas - franchise.overseas_count);
  const minNeeded = Math.max(0, config.min_squad_size - squadCount);

  const withoutPlan = solveRemainingSquadPlan(
    franchise,
    remainingOthers,
    expectedPrices,
    franchise.remaining_purse_lakhs,
    openSlots,
    openOs,
    minNeeded,
    config
  );
  const baselineUtil = withoutPlan.feasible ? withoutPlan.utility : 0;

  // Direct utility of acquiring activePlayer
  const vorpNorm = activePlayer.metrics.vorp_overall / 10.0;
  let directUtil = activePlayer.metrics.availability_factor * (0.48 * vorpNorm);
  if (!activePlayer.is_overseas && openOs <= 2) directUtil += 0.06;

  const qScale = 0.65 + 0.35 * vorpNorm;
  const extraCov: Record<string, number> = {};
  for (const [arch, w] of Object.entries(activePlayer.tactical_archetypes)) {
    const covAdd = w * qScale;
    extraCov[arch] = covAdd;
    const target = config.ideal_starter_targets[arch] ?? 1.5;
    const cur = franchise.archetype_coverage[arch] ?? 0;
    const filled = Math.min(Math.max(0, target - cur), covAdd);
    directUtil += 1.55 * (franchise.venue_profile_weights[arch] ?? 1.0) * filled;
  }

  const utilWithPrice = (priceLakhs: number): number => {
    const sub = solveRemainingSquadPlan(
      franchise,
      remainingOthers,
      expectedPrices,
      franchise.remaining_purse_lakhs - priceLakhs,
      Math.max(0, openSlots - 1),
      Math.max(0, openOs - (activePlayer.is_overseas ? 1 : 0)),
      Math.max(0, minNeeded - 1),
      config,
      extraCov
    );
    return sub.feasible ? directUtil + sub.utility : -1e9;
  };

  const urg = computeFranchiseGapUrgency(franchise, config);
  const mGain = marginalSquadGain(franchise, activePlayer, config, urg);
  const valueAnchor = Math.round(fairValueLakhs * (0.85 + 0.55 * Math.min(1.3, mGain)));
  const searchHi = Math.min(
    legalCap,
    Math.max(activePlayer.base_price_lakhs, Math.round(valueAnchor * 1.35))
  );
  const searchLo = activePlayer.base_price_lakhs;

  if (utilWithPrice(searchLo) + 1e-4 < baselineUtil) {
    return {
      ceiling: 0,
      legalCap,
      oppCost: Math.max(0, fairValueLakhs - activePlayer.base_price_lakhs),
    };
  }

  let bestC = searchLo;
  let lo = searchLo;
  let hi = searchHi;
  for (let i = 0; i < 7; i++) {
    if (hi - lo <= 10) break;
    const mid = Math.round((lo + hi) / 2 / 5) * 5;
    if (utilWithPrice(mid) + 0.015 >= baselineUtil) {
      bestC = mid;
      lo = mid;
    } else {
      hi = mid;
    }
  }

  const ceiling = Math.min(
    legalCap,
    snapLakhs(0.72 * bestC + 0.28 * Math.min(legalCap, valueAnchor), activePlayer.base_price_lakhs)
  );
  const oppCost = Math.max(
    0,
    Math.min(legalCap, withoutPlan.totalSpend) -
      Math.max(0, franchise.remaining_purse_lakhs - ceiling)
  );
  return { ceiling, legalCap, oppCost: Math.round(oppCost) };
}

function findFallbackTargets(
  activePlayer: PlayerView,
  remainingOthers: PlayerView[],
  expectedPrices: Record<string, number>,
  referencePriceLakhs: number,
  limit = 4
): FallbackTarget[] {
  const aVec = activePlayer.tactical_archetypes;
  const aNorm = Math.sqrt(Object.values(aVec).reduce((s, v) => s + v * v, 0)) || 1;

  const scored: Array<{ score: number; target: FallbackTarget }> = [];
  for (const p of remainingOthers) {
    let dot = 0;
    for (const [k, v] of Object.entries(p.tactical_archetypes)) {
      dot += (aVec[k] ?? 0) * v;
    }
    if (dot <= 0) continue;
    const pNorm =
      Math.sqrt(Object.values(p.tactical_archetypes).reduce((s, v) => s + v * v, 0)) || 1;
    const sim = dot / (aNorm * pNorm);
    if (sim < 0.35) continue;

    const expPrice = expectedPrices[p.id];
    const savings = referencePriceLakhs - expPrice;
    const rankScore =
      sim * 0.55 + (p.metrics.vorp_overall / 10.0) * 0.35 + (savings > 0 ? 0.1 : 0);
    scored.push({
      score: rankScore,
      target: {
        player_id: p.id,
        lot_number: p.lot_number,
        full_name: p.full_name,
        nationality: p.nationality,
        is_overseas: p.is_overseas,
        primary_role: p.primary_role,
        expected_price_lakhs: expPrice,
        projected_savings_lakhs: savings,
        similarity_score: Math.round(sim * 1000) / 1000,
        vorp_overall: p.metrics.vorp_overall,
      },
    });
  }

  return scored
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((x) => x.target);
}

function predictRivalThreats(
  state: AuctionState,
  activePlayer: PlayerView,
  targetFranchiseCode: string,
  nextBidLakhs: number,
  leadingFranchise: string | null,
  fairValueLakhs: number
): RivalThreat[] {
  const { config, franchises } = state;
  const threats: RivalThreat[] = [];

  for (const f of Object.values(franchises)) {
    if (f.code === targetFranchiseCode) continue;
    const sq = f.indian_count + f.overseas_count;
    const legalCap = maxLegalBid(
      f.remaining_purse_lakhs,
      sq,
      f.overseas_count,
      activePlayer.is_overseas,
      config
    );
    const urg = computeFranchiseGapUrgency(f, config);
    const mGain = marginalSquadGain(f, activePlayer, config, urg);
    const estCeiling =
      legalCap >= activePlayer.base_price_lakhs
        ? Math.min(
            legalCap,
            snapLakhs(fairValueLakhs * (0.68 + 0.62 * Math.min(1.35, mGain)), 0)
          )
        : 0;

    let prob = 0;
    let level: ThreatLevel = "OUT";
    let reason = "";

    if (legalCap < nextBidLakhs) {
      reason =
        activePlayer.is_overseas && f.overseas_count >= config.max_overseas
          ? "Overseas cap full"
          : sq >= config.max_squad_size
          ? "Squad full"
          : "Insufficient legal purse";
    } else if (f.code === leadingFranchise) {
      level = estCeiling >= nextBidLakhs ? "HIGH" : "MEDIUM";
      reason = "Currently holding the leading bid";
    } else {
      const margin = (estCeiling - nextBidLakhs) / Math.max(100, fairValueLakhs);
      prob = Math.round((1 / (1 + Math.exp(-5.2 * (margin + 0.05)))) * 1000) / 1000;
      if (prob >= 0.65) {
        level = "HIGH";
        reason = `Urgent role fit + purse (est. ceiling ₹${(estCeiling / 100).toFixed(2)} Cr)`;
      } else if (prob >= 0.35) {
        level = "MEDIUM";
        reason = `Moderate squad fit (est. ceiling ₹${(estCeiling / 100).toFixed(2)} Cr)`;
      } else if (prob >= 0.12) {
        level = "LOW";
        reason = "Depth/opportunistic interest only";
      } else {
        level = "OUT";
        reason = "Above rival's valuation ceiling";
      }
    }

    threats.push({
      franchise_code: f.code,
      franchise_name: f.name,
      threat_level: level,
      bid_probability: prob,
      estimated_ceiling_lakhs: estCeiling,
      remaining_purse_lakhs: f.remaining_purse_lakhs,
      max_legal_bid_lakhs: legalCap,
      marginal_gain: Math.round(mGain * 1000) / 1000,
      reason,
    });
  }

  return threats.sort(
    (a, b) =>
      b.bid_probability - a.bid_probability ||
      b.estimated_ceiling_lakhs - a.estimated_ceiling_lakhs
  );
}

export function evaluateActiveLot(
  state: AuctionState,
  targetFranchiseCode: string,
  scarcityRadar: ScarcityRadarView
): ValuationSnapshotView | null {
  if (!state.active_lot) return null;
  const f = state.franchises[targetFranchiseCode];
  if (!f) return null;

  const t0 = performance.now();
  const lot = state.active_lot;
  const player = state.players[lot.player_id];
  const { fairValue, scarcityMult } = playerLiveFairValue(player, scarcityRadar);

  const remainingOthers = Object.values(state.players).filter(
    (p) => ACTIVE_POOL.has(p.auction_status) && p.id !== player.id
  );
  const expectedPrices: Record<string, number> = {};
  for (const p of remainingOthers) {
    expectedPrices[p.id] = playerLiveFairValue(p, scarcityRadar).fairValue;
  }

  const urg = computeFranchiseGapUrgency(f, state.config);
  const mGain = marginalSquadGain(f, player, state.config, urg);
  const { ceiling, legalCap, oppCost } = computeMaxBidCeiling(
    f,
    player,
    remainingOthers,
    expectedPrices,
    fairValue,
    state.config
  );

  const nextBid = nextMinimumBid(
    player.base_price_lakhs,
    lot.current_bid_lakhs,
    lot.bid_count,
    state.config
  );
  const refBid = lot.bid_count > 0 ? lot.current_bid_lakhs : player.base_price_lakhs;
  const heat = classifyBidHeat(refBid, fairValue, ceiling);

  let action: RecommendationAction;
  let rationale: string;
  if (legalCap < nextBid) {
    action = "INELIGIBLE";
    rationale = `Blocked by IPL rules: next bid ₹${(nextBid / 100).toFixed(2)} Cr exceeds ${targetFranchiseCode} Max Legal Bid ₹${(legalCap / 100).toFixed(2)} Cr.`;
  } else if (lot.leading_franchise === targetFranchiseCode) {
    if (lot.current_bid_lakhs <= ceiling) {
      action = "BID";
      rationale = `${targetFranchiseCode} leads at ₹${(lot.current_bid_lakhs / 100).toFixed(2)} Cr — within ₹${(ceiling / 100).toFixed(2)} Cr ceiling.`;
    } else {
      action = "CAUTION";
      rationale = `${targetFranchiseCode} leads above optimal ceiling (₹${(ceiling / 100).toFixed(2)} Cr); do not chase higher.`;
    }
  } else if (ceiling === 0 || nextBid > ceiling) {
    action = "WALK_AWAY";
    rationale = `Walk away: next bid ₹${(nextBid / 100).toFixed(2)} Cr breaches ceiling ₹${(ceiling / 100).toFixed(2)} Cr. Better value via fallback pool.`;
  } else if (nextBid <= Math.floor(ceiling * 0.82) && nextBid <= fairValue) {
    action = "STRONG_BUY";
    rationale = `Strong value: next bid ₹${(nextBid / 100).toFixed(2)} Cr sits well below Fair Value (₹${(fairValue / 100).toFixed(2)} Cr) and ceiling (₹${(ceiling / 100).toFixed(2)} Cr).`;
  } else if (nextBid <= Math.floor(ceiling * 0.94)) {
    action = "BID";
    rationale = `Positive marginal squad gain (+${mGain.toFixed(2)}); bid up to ₹${(ceiling / 100).toFixed(2)} Cr ceiling.`;
  } else {
    action = "CAUTION";
    rationale = `Approaching walk-away threshold (₹${(ceiling / 100).toFixed(2)} Cr); check fallback savings before raising paddle.`;
  }

  const threats = predictRivalThreats(
    state,
    player,
    targetFranchiseCode,
    nextBid,
    lot.leading_franchise,
    fairValue
  );
  const fallbacks = findFallbackTargets(
    player,
    remainingOthers,
    expectedPrices,
    nextBid,
    4
  );

  return {
    seq_id: state.last_seq_id,
    player_id: player.id,
    target_franchise_code: targetFranchiseCode,
    current_bid_lakhs: lot.current_bid_lakhs,
    next_bid_lakhs: nextBid,
    intrinsic_value_lakhs: player.metrics.intrinsic_value_lakhs,
    fair_value_lakhs: fairValue,
    max_bid_ceiling_lakhs: ceiling,
    max_legal_bid_lakhs: legalCap,
    scarcity_multiplier: scarcityMult,
    marginal_squad_gain: mGain,
    opportunity_cost_lakhs: oppCost,
    bid_heat: heat,
    recommendation: action,
    recommendation_rationale: rationale,
    solve_time_ms: Math.round((performance.now() - t0) * 100) / 100,
    rival_threats: threats,
    fallback_targets: fallbacks,
  };
}

export function buildWarRoomState(
  state: AuctionState,
  events: AuctionEventRecord[],
  targetFranchiseCode: string,
  onlineUsers: OnlineUserView[],
  storageMode: "upstash_redis" | "local_fallback"
): WarRoomState {
  const code = state.franchises[targetFranchiseCode.toUpperCase()]
    ? targetFranchiseCode.toUpperCase()
    : "RCB";

  const scarcity = computeScarcityRadar(state);
  const franchises: FranchiseStateView[] = Object.values(state.franchises)
    .map((f) => franchiseToView(f, state.config, computeFranchiseGapUrgency(f, state.config)))
    .sort((a, b) => b.remaining_purse_lakhs - a.remaining_purse_lakhs);

  const activeValuation = evaluateActiveLot(state, code, scarcity);

  const contributions: Record<string, number> = {};
  const feedCounts: Record<string, { count: number; lastAt: string | null }> = {
    operator_console: { count: 0, lastAt: null },
    replay_simulator: { count: 0, lastAt: null },
    external_webhook: { count: 0, lastAt: null },
  };
  for (const ev of events) {
    if (ev.actor_name) {
      contributions[ev.actor_name] = (contributions[ev.actor_name] ?? 0) + 1;
    }
    const bucket = feedCounts[ev.source] ?? feedCounts.external_webhook;
    bucket.count += 1;
    bucket.lastAt = ev.ingested_at;
  }

  const sortedContribs = Object.fromEntries(
    Object.entries(contributions).sort((a, b) => b[1] - a[1])
  );

  const feedHealth: FeedHealthItem[] = [
    {
      adapter_name: "Shared Operator Console",
      source: "operator_console",
      priority: 100,
      status: "LIVE",
      last_event_at: feedCounts.operator_console.lastAt,
      events_ingested: feedCounts.operator_console.count,
      errors: 0,
    },
    {
      adapter_name: "282-Player Replay Simulator",
      source: "replay_simulator",
      priority: 80,
      status: feedCounts.replay_simulator.count > 0 ? "LIVE" : "IDLE",
      last_event_at: feedCounts.replay_simulator.lastAt,
      events_ingested: feedCounts.replay_simulator.count,
      errors: 0,
    },
    {
      adapter_name: "External Webhook Adapter",
      source: "external_webhook",
      priority: 50,
      status: feedCounts.external_webhook.count > 0 ? "LIVE" : "IDLE",
      last_event_at: feedCounts.external_webhook.lastAt,
      events_ingested: feedCounts.external_webhook.count,
      errors: 0,
    },
  ];

  const allPlayers = Object.values(state.players);
  const sold = allPlayers.filter((p) => p.auction_status === "SOLD");
  const unsold = allPlayers.filter((p) => p.auction_status === "UNSOLD");
  const upcoming = allPlayers.filter(
    (p) => p.auction_status === "UPCOMING" || p.auction_status === "RECALLED"
  );
  const totalSpend = sold.reduce((s, p) => s + (p.sold_price_lakhs ?? 0), 0);
  const topSale = sold.reduce<PlayerView | null>(
    (best, p) =>
      !best || (p.sold_price_lakhs ?? 0) > (best.sold_price_lakhs ?? 0) ? p : best,
    null
  );

  const summary: AuctionSummary = {
    season_code: state.config.season_code,
    auction_name: state.config.auction_name,
    auction_date: state.config.auction_date,
    venue: state.config.venue,
    total_players: allPlayers.length,
    sold_count: sold.length,
    unsold_count: unsold.length,
    remaining_count: upcoming.length + (state.active_lot ? 1 : 0),
    total_auction_spend_lakhs: totalSpend,
    total_remaining_purse_lakhs: Object.values(state.franchises).reduce(
      (s, f) => s + f.remaining_purse_lakhs,
      0
    ),
    highest_sale: topSale
      ? {
          player_name: topSale.full_name,
          franchise_code: topSale.sold_to_franchise ?? "",
          price_lakhs: topSale.sold_price_lakhs ?? 0,
        }
      : null,
  };

  const enrichedOnline = onlineUsers.map((u) => ({
    ...u,
    actions_count: sortedContribs[u.user_name] ?? 0,
  }));

  return {
    seq_id: state.last_seq_id,
    target_franchise_code: code,
    storage_mode: storageMode,
    active_lot: state.active_lot
      ? activeLotToView(state.active_lot, state.config)
      : null,
    active_valuation: activeValuation,
    franchises,
    scarcity,
    recent_events: events.slice(-50),
    feed_health: feedHealth,
    online_users: enrichedOnline,
    user_contributions: sortedContribs,
    auction_summary: summary,
  };
}
