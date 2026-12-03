"use client";

import React from "react";
import {
  AlertTriangle,
  ArrowRight,
  Flame,
  Gavel,
  ShieldCheck,
  TrendingUp,
  Zap,
} from "lucide-react";
import type { ActiveLotView, PlayerView, ValuationSnapshotView } from "@/types/auction";
import {
  formatINR,
  heatBadgeStyle,
  recommendationBadgeStyle,
  threatBadgeStyle,
} from "@/lib/format";

interface Props {
  activeLot: ActiveLotView | null;
  valuation: ValuationSnapshotView | null;
  players: PlayerView[];
  targetFranchise: string;
  onOpenNextLot: () => void;
  onOpenSpecificLot: (playerId: string) => void;
}

export function LivePodiumHUD({
  activeLot,
  valuation,
  players,
  targetFranchise,
  onOpenNextLot,
  onOpenSpecificLot,
}: Props) {
  if (!activeLot || !valuation) {
    const upNext = players
      .filter((p) => p.auction_status === "UPCOMING" || p.auction_status === "RECALLED")
      .slice(0, 6);

    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-slate-800 text-slate-400">
              <Gavel className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-100">
                Auction Podium Standby — Up Next (Shared Pool)
              </h2>
              <p className="text-xs text-slate-400">
                Press{" "}
                <kbd className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-xs text-slate-200">
                  N
                </kbd>
                , pick any player below, or click <strong>Run</strong> in Dry-Run Sim.
              </p>
            </div>
          </div>
          <button
            onClick={onOpenNextLot}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-emerald-500"
          >
            Open Next Lot <ArrowRight className="h-4 w-4" />
          </button>
        </div>

        {upNext.length > 0 && (
          <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {upNext.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-[11px] text-slate-500">
                      #{p.lot_number}
                    </span>
                    <span className="truncate text-sm font-semibold text-white">
                      {p.full_name}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {p.set_code} · {p.primary_role} ·{" "}
                    {p.is_overseas ? p.nationality.slice(0, 3).toUpperCase() : "IND"} ·
                    Base {formatINR(p.base_price_lakhs)}
                  </div>
                </div>
                <button
                  onClick={() => onOpenSpecificLot(p.id)}
                  className="ml-2 shrink-0 rounded bg-slate-800 px-2.5 py-1 text-[11px] font-semibold text-emerald-300 hover:bg-emerald-600 hover:text-white"
                >
                  Open
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  const gaugeMax = Math.max(
    valuation.max_legal_bid_lakhs > 0 ? Math.min(valuation.max_legal_bid_lakhs, Math.max(valuation.max_bid_ceiling_lakhs, valuation.fair_value_lakhs, valuation.next_bid_lakhs) * 1.25) : 500,
    valuation.next_bid_lakhs * 1.15,
    100
  );
  const pct = (v: number) => Math.min(100, Math.max(0, (v / gaugeMax) * 100));

  return (
    <div className="space-y-4">
      {/* Main Podium + Decision Card */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-5 shadow-lg">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-slate-400">
              <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-slate-200">
                LOT #{activeLot.lot_number}
              </span>
              <span>{activeLot.primary_role}</span>
              <span>•</span>
              <span
                className={
                  activeLot.is_overseas ? "text-amber-300" : "text-emerald-300"
                }
              >
                {activeLot.is_overseas ? "OVERSEAS" : "INDIAN"}
              </span>
              <span>•</span>
              <span>Base {formatINR(activeLot.base_price_lakhs)}</span>
            </div>
            <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-white">
              {activeLot.player_name}
            </h2>
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`rounded-md px-2.5 py-1 text-xs font-semibold ${heatBadgeStyle(
                valuation.bid_heat
              )}`}
            >
              <Flame className="mr-1 inline h-3.5 w-3.5" />
              {valuation.bid_heat}
            </span>
            <span
              className={`rounded-lg border px-3 py-1.5 text-sm font-bold tracking-wide ${recommendationBadgeStyle(
                valuation.recommendation
              )}`}
            >
              {valuation.recommendation.replace("_", " ")}
            </span>
          </div>
        </div>

        {/* Key Numbers Strip */}
        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-5">
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
            <div className="text-[11px] uppercase text-slate-400">Current Bid</div>
            <div className="mt-1 font-mono text-xl font-bold tabular-nums text-white">
              {activeLot.bid_count > 0
                ? formatINR(activeLot.current_bid_lakhs)
                : "Opening"}
            </div>
            <div className="mt-0.5 text-xs text-slate-400">
              {activeLot.leading_franchise
                ? `Lead: ${activeLot.leading_franchise}`
                : `Next: ${formatINR(activeLot.next_min_bid_lakhs)}`}
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
            <div className="text-[11px] uppercase text-slate-400">Live Fair Value</div>
            <div className="mt-1 font-mono text-xl font-bold tabular-nums text-sky-300">
              {formatINR(valuation.fair_value_lakhs)}
            </div>
            <div className="mt-0.5 text-xs text-slate-400">
              Inflation ×{valuation.scarcity_multiplier.toFixed(2)}
            </div>
          </div>

          <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/20 p-3">
            <div className="text-[11px] uppercase text-emerald-300">
              {targetFranchise} MILP Ceiling
            </div>
            <div className="mt-1 font-mono text-xl font-bold tabular-nums text-emerald-300">
              {formatINR(valuation.max_bid_ceiling_lakhs)}
            </div>
            <div className="mt-0.5 text-xs text-emerald-200/70">
              Solve {valuation.solve_time_ms.toFixed(1)} ms
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
            <div className="text-[11px] uppercase text-slate-400">Max Legal Bid</div>
            <div className="mt-1 font-mono text-xl font-bold tabular-nums text-slate-200">
              {formatINR(valuation.max_legal_bid_lakhs)}
            </div>
            <div className="mt-0.5 text-xs text-slate-400">
              After 18-slot reserve
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
            <div className="text-[11px] uppercase text-slate-400">Squad Gain</div>
            <div className="mt-1 font-mono text-xl font-bold tabular-nums text-amber-300">
              +{valuation.marginal_squad_gain.toFixed(2)}
            </div>
            <div className="mt-0.5 text-xs text-slate-400">
              Base {formatINR(valuation.intrinsic_value_lakhs)}
            </div>
          </div>
        </div>

        {/* Visual Bid vs Ceiling Gauge */}
        <div className="mt-5">
          <div className="mb-1.5 flex items-center justify-between text-xs text-slate-400">
            <span>Next Bid ({formatINR(valuation.next_bid_lakhs)}) vs. MILP Walk-Away Ceiling</span>
            <span className="font-mono text-slate-300">
              Ceiling: {formatINR(valuation.max_bid_ceiling_lakhs)}
            </span>
          </div>
          <div className="relative h-3.5 w-full overflow-hidden rounded-full bg-slate-800">
            {/* Safe zone up to MILP ceiling */}
            <div
              className="absolute inset-y-0 left-0 bg-emerald-500/30"
              style={{ width: `${pct(valuation.max_bid_ceiling_lakhs)}%` }}
            />
            {/* Fair value marker */}
            <div
              className="absolute inset-y-0 w-0.5 bg-sky-400"
              style={{ left: `${pct(valuation.fair_value_lakhs)}%` }}
              title={`Fair Value: ${formatINR(valuation.fair_value_lakhs)}`}
            />
            {/* Current / Next Bid bar */}
            <div
              className={`absolute inset-y-0 left-0 transition-all duration-200 ${
                valuation.next_bid_lakhs > valuation.max_bid_ceiling_lakhs
                  ? "bg-rose-500"
                  : valuation.next_bid_lakhs > valuation.max_bid_ceiling_lakhs * 0.9
                  ? "bg-amber-400"
                  : "bg-emerald-400"
              }`}
              style={{ width: `${pct(valuation.next_bid_lakhs)}%` }}
            />
          </div>
          <p className="mt-2.5 flex items-center gap-2 text-xs text-slate-300">
            {valuation.recommendation === "WALK_AWAY" ||
            valuation.recommendation === "INELIGIBLE" ? (
              <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
            ) : (
              <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
            )}
            {valuation.recommendation_rationale}
          </p>
        </div>
      </div>

      {/* Rival Threats & Fallback Targets */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Rival Threats */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
              <Zap className="h-4 w-4 text-amber-400" />
              Live Rival Bidding Threats
            </h3>
            <span className="text-xs text-slate-400">
              At {formatINR(valuation.next_bid_lakhs)}
            </span>
          </div>
          <div className="space-y-2">
            {valuation.rival_threats.slice(0, 5).map((r) => (
              <div
                key={r.franchise_code}
                className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold text-white">
                      {r.franchise_code}
                    </span>
                    <span
                      className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${threatBadgeStyle(
                        r.threat_level
                      )}`}
                    >
                      {r.threat_level}
                    </span>
                    <span className="font-mono text-xs text-slate-400">
                      {(r.bid_probability * 100).toFixed(0)}% prob
                    </span>
                  </div>
                  <p className="truncate text-xs text-slate-400">{r.reason}</p>
                </div>
                <div className="ml-3 shrink-0 text-right">
                  <div className="font-mono text-xs font-semibold text-slate-200">
                    Ceil {formatINR(r.estimated_ceiling_lakhs)}
                  </div>
                  <div className="font-mono text-[11px] text-slate-500">
                    Purse {formatINR(r.remaining_purse_lakhs)}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Fallback Targets */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
              <TrendingUp className="h-4 w-4 text-sky-400" />
              Top Fallback Alternatives in Pool
            </h3>
            <span className="text-xs text-slate-400">If you pass</span>
          </div>
          <div className="space-y-2">
            {valuation.fallback_targets.length === 0 ? (
              <p className="text-xs text-slate-500">
                No direct tactical replacements left in the remaining pool.
              </p>
            ) : (
              valuation.fallback_targets.map((fb) => (
                <div
                  key={fb.player_id}
                  className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-slate-500">
                        #{fb.lot_number}
                      </span>
                      <span className="truncate text-sm font-medium text-white">
                        {fb.full_name}
                      </span>
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                        {fb.is_overseas ? fb.nationality.slice(0, 3).toUpperCase() : "IND"}
                      </span>
                    </div>
                    <div className="text-xs text-slate-400">
                      VORP {fb.vorp_overall.toFixed(1)} · Match{" "}
                      {(fb.similarity_score * 100).toFixed(0)}%
                    </div>
                  </div>
                  <div className="ml-3 shrink-0 text-right">
                    <div className="font-mono text-xs font-semibold text-sky-300">
                      Est. {formatINR(fb.expected_price_lakhs)}
                    </div>
                    <div
                      className={`font-mono text-[11px] ${
                        fb.projected_savings_lakhs >= 0
                          ? "text-emerald-400"
                          : "text-rose-400"
                      }`}
                    >
                      {fb.projected_savings_lakhs >= 0
                        ? `Save ${formatINR(fb.projected_savings_lakhs)}`
                        : `+${formatINR(Math.abs(fb.projected_savings_lakhs))}`}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
