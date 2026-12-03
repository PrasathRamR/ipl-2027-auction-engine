import type { BidHeat, RecommendationAction, ThreatLevel } from "@/types/auction";

export function formatINR(lakhs: number | null | undefined): string {
  if (lakhs === null || lakhs === undefined) return "—";
  if (lakhs === 0) return "₹0";
  const abs = Math.abs(lakhs);
  const sign = lakhs < 0 ? "-" : "";
  if (abs >= 100) {
    return `${sign}₹${(abs / 100).toFixed(2)} Cr`;
  }
  return `${sign}₹${abs} L`;
}

export const ARCHETYPE_LABELS: Record<string, string> = {
  PP_OPENER: "PP Opener",
  ANCHOR_TOP: "Anchor Top",
  SPIN_BASHER_MID: "Spin Basher",
  FINISHER: "Finisher",
  WK_BATTER: "WK-Batter",
  PACE_AR: "Pace AR",
  SPIN_AR: "Spin AR",
  PP_PACER: "PP Pacer",
  DEATH_PACER: "Death Pacer",
  QUALITY_SPINNER: "Spinner",
};

export const ARCHETYPE_SHORT: Record<string, string> = {
  PP_OPENER: "OPN",
  ANCHOR_TOP: "ANC",
  SPIN_BASHER_MID: "SPB",
  FINISHER: "FIN",
  WK_BATTER: "WK",
  PACE_AR: "PAR",
  SPIN_AR: "SAR",
  PP_PACER: "PPP",
  DEATH_PACER: "DTH",
  QUALITY_SPINNER: "SPN",
};

export function recommendationBadgeStyle(action: RecommendationAction): string {
  switch (action) {
    case "STRONG_BUY":
      return "bg-emerald-500/20 text-emerald-300 border-emerald-500/50";
    case "BID":
      return "bg-sky-500/20 text-sky-300 border-sky-500/50";
    case "CAUTION":
      return "bg-amber-500/20 text-amber-300 border-amber-500/50";
    case "WALK_AWAY":
      return "bg-rose-500/20 text-rose-300 border-rose-500/50";
    case "INELIGIBLE":
      return "bg-slate-700/60 text-slate-300 border-slate-600";
  }
}

export function heatBadgeStyle(heat: BidHeat): string {
  switch (heat) {
    case "STEAL":
      return "bg-emerald-500/20 text-emerald-300";
    case "UNDERVALUED":
      return "bg-teal-500/20 text-teal-300";
    case "FAIR":
      return "bg-sky-500/20 text-sky-300";
    case "STRETCH":
      return "bg-amber-500/20 text-amber-300";
    case "OVERPAY":
      return "bg-rose-500/20 text-rose-300";
  }
}

export function threatBadgeStyle(level: ThreatLevel): string {
  switch (level) {
    case "HIGH":
      return "bg-rose-500/20 text-rose-300 border-rose-500/40";
    case "MEDIUM":
      return "bg-amber-500/20 text-amber-300 border-amber-500/40";
    case "LOW":
      return "bg-slate-700/50 text-slate-300 border-slate-600/60";
    case "OUT":
      return "bg-slate-900 text-slate-500 border-slate-800";
  }
}

export function gapCellColor(urgency: number): string {
  if (urgency >= 0.65) return "bg-rose-500/35 text-rose-200 border-rose-500/40";
  if (urgency >= 0.42) return "bg-amber-500/30 text-amber-200 border-amber-500/40";
  if (urgency >= 0.22) return "bg-sky-500/20 text-sky-200 border-sky-500/30";
  return "bg-emerald-500/20 text-emerald-300 border-emerald-500/30";
}
