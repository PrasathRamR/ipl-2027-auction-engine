import type { AuctionResult } from "./auctionResults";

export type FrozenLot = {
  lot: number;
  name: string;
  reserve: number;
  band: readonly number[];
  saleScore: number;
  openingTeams: readonly string[];
};
export type FrozenForecasts = {
  commit: string;
  maxWidth: number;
  unsoldBelow: number;
  soldAbove: number;
  lots: readonly FrozenLot[];
};
export type Outlook = "Likely sold" | "Uncertain" | "Likely unsold";
export type PriceComparison = {
  error: number;
  missBy: number;
  position: "Inside band" | "Above band" | "Below band";
  teamRank: number | null;
};
export type AuditRow =
  | { kind: "matched"; lot: number; name: string; forecast: FrozenLot; actual: AuctionResult; outlook: Outlook; comparison: PriceComparison | null }
  | { kind: "not-final"; lot: number; name: string; forecast: FrozenLot; actual: null; outlook: Outlook; comparison: null }
  | { kind: "no-forecast"; lot: number; name: string; forecast: null; actual: AuctionResult; outlook: null; comparison: null };

function median(values: number[]) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

const identity = (name: string) => name.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]/g, "");

export function evaluateForecasts(baseline: FrozenForecasts, final: readonly AuctionResult[]) {
  const finalsByLot = new Map(final.map(p => [p.lot, p]));
  const rows: AuditRow[] = [];
  const matrix: Record<Outlook, { sold: number; unsold: number }> = {
    "Likely sold": { sold: 0, unsold: 0 },
    "Uncertain": { sold: 0, unsold: 0 },
    "Likely unsold": { sold: 0, unsold: 0 },
  };
  if (finalsByLot.size !== final.length || new Set(baseline.lots.map(f => f.lot)).size !== baseline.lots.length) {
    throw new Error("Duplicate lot ID in auction audit inputs");
  }
  for (const forecast of baseline.lots) {
    const { lot, name, reserve, saleScore, band: [center, low, high] } = forecast;
    const candidate = finalsByLot.get(lot);
    const outlook: Outlook = saleScore < baseline.unsoldBelow ? "Likely unsold"
      : saleScore >= baseline.soldAbove ? "Likely sold" : "Uncertain";
    if (!candidate || candidate.reserveLakhs !== reserve || identity(candidate.name) !== identity(name)) {
      rows.push({ kind: "not-final", lot, name, forecast, actual: null, outlook, comparison: null });
      continue;
    }
    finalsByLot.delete(lot);
    matrix[outlook][candidate.outcome]++;
    let comparison: PriceComparison | null = null;
    if (candidate.outcome === "sold") {
      const actual = candidate.priceLakhs;
      const rank = forecast.openingTeams.indexOf(candidate.team);
      comparison = {
        error: actual - center,
        missBy: Math.max(low - actual, actual - high, 0),
        position: actual > high ? "Above band" : actual < low ? "Below band" : "Inside band",
        teamRank: rank < 0 ? null : rank + 1,
      };
    }
    rows.push({ kind: "matched", lot, name: candidate.name, forecast, actual: candidate, outlook, comparison });
  }
  for (const actual of finalsByLot.values()) {
    rows.push({ kind: "no-forecast", lot: actual.lot, name: actual.name, forecast: null, actual, outlook: null, comparison: null });
  }
  const comparable = rows.flatMap(r => r.comparison ? [r.comparison] : []);
  const errors = comparable.map(r => Math.abs(r.error));
  const sum = (n: number[]) => n.reduce((a, b) => a + b, 0);
  const matched = rows.filter(r => r.kind === "matched").length;
  return { rows, stats: {
    matched,
    noForecast: final.length - matched,
    notFinal: baseline.lots.length - matched,
    sales: comparable.length,
    hits: comparable.filter(r => r.position === "Inside band").length,
    above: comparable.filter(r => r.position === "Above band").length,
    below: comparable.filter(r => r.position === "Below band").length,
    medianAbsError: median(errors),
    meanAbsError: errors.length ? sum(errors) / errors.length : null,
    topOne: comparable.filter(r => r.teamRank === 1).length,
    topThree: comparable.filter(r => r.teamRank !== null && r.teamRank <= 3).length,
    unbought: sum(Object.values(matrix).map(v => v.unsold)),
    matrix,
  } };
}

export type ForecastAudit = ReturnType<typeof evaluateForecasts>;
