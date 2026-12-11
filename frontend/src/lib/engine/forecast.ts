import type { FranchiseStateView, PlayerView } from "../../types/auction";

export interface LotForecast {
  name: string;
  base: number;
  price: number[];
  team_prior: number[];
}

export interface AuctionForecast {
  version: string;
  teams: string[];
  backtest: {
    season: number;
    n_sold: number;
    typical_hits: number;
    wide_hits: number;
    typical_median_width_lakhs: number;
    wide_median_width_lakhs: number;
    historical_team_top1_hits: number;
    historical_team_top3_hits: number;
  };
  lots: Record<string, LotForecast>;
}

export function matchForecast(player: PlayerView, forecast: AuctionForecast) {
  const lot = forecast.lots[String(player.lot_number)];
  return lot?.name === player.full_name && lot.base === player.base_price_lakhs ? lot : null;
}

export function shortlist(
  player: PlayerView,
  lot: LotForecast,
  teams: string[],
  franchises: FranchiseStateView[],
) {
  if (player.auction_status === "SOLD" || player.auction_status === "UNSOLD") return [];
  const [center, low, high] = lot.price;
  const roles = Object.entries(player.tactical_archetypes).filter(([, weight]) => weight > 0);
  const roleTotal = roles.reduce((sum, [, weight]) => sum + weight, 0) || 1;
  return franchises.flatMap((f) => {
    const cap = player.is_overseas ? f.max_legal_bid_overseas_lakhs : f.max_legal_bid_indian_lakhs;
    if (!f.open_slots || (player.is_overseas && !f.open_overseas_slots) || cap < lot.base) return [];
    const need = roles.reduce((sum, [role, weight]) => sum + weight * (f.archetype_gap_urgency[role] ?? 0), 0) / roleTotal;
    const affordability = Math.min(1, cap / Math.max(center, lot.base));
    const prior = Math.min(1, (lot.team_prior[teams.indexOf(f.code)] ?? 0.1) / 0.20);
    const score = 0.55 * need + 0.30 * affordability + 0.15 * prior;
    return [{ code: f.code, score, cap, typical: cap >= low ? [low, Math.min(high, cap)] : null }];
  }).sort((a, b) => b.score - a.score || a.code.localeCompare(b.code)).slice(0, 3);
}
