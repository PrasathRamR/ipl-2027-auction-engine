"use client";

import React from "react";
import type { FranchiseStateView, PlayerView } from "@/types/auction";
import { formatINR } from "@/lib/format";

interface Props {
  franchise: FranchiseStateView | undefined;
  players: PlayerView[];
}

export function SquadViewer({ franchise, players }: Props) {
  if (!franchise) return null;

  const retained = franchise.retained_players || [];
  const bought = players.filter((p) => p.sold_to_franchise === franchise.code);

  return (
    <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-100">
            {franchise.name} ({franchise.code}) — Existing &amp; Live Squad
          </h3>
          <p className="text-xs text-slate-400">
            {franchise.home_venue} · Squad {franchise.squad_count}/25 (
            {franchise.overseas_count}/8 OS) · Remaining Purse{" "}
            {formatINR(franchise.remaining_purse_lakhs)}
          </p>
        </div>
        <div className="flex items-center gap-2 font-mono text-xs">
          <span className="rounded bg-slate-800 px-2 py-1 text-slate-200">
            Retained: {retained.length}
          </span>
          <span className="rounded bg-emerald-500/20 px-2 py-1 text-emerald-300">
            Auction Buys: {bought.length}
          </span>
        </div>
      </div>

      {bought.length > 0 && (
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
            IPL 2027 Auction Signings ({bought.length})
          </h4>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {bought.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between rounded-lg border border-emerald-500/30 bg-emerald-950/20 px-3 py-2 text-xs"
              >
                <div className="min-w-0">
                  <div className="truncate font-semibold text-white">
                    {p.full_name}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    {p.primary_role} · {p.is_overseas ? p.nationality : "India"}
                  </div>
                </div>
                <span className="ml-2 shrink-0 font-mono font-bold text-emerald-300">
                  {formatINR(p.sold_price_lakhs)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div>
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
          Pre-Auction Retained &amp; Traded Core ({retained.length})
        </h4>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {retained.map((p) => (
            <div
              key={p.full_name}
              className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5">
                  <span className="truncate font-semibold text-slate-100">
                    {p.full_name}
                    {p.is_captain ? " (C)" : ""}
                  </span>
                  {p.acquisition_type === "TRADED_IN" && (
                    <span className="rounded bg-sky-500/20 px-1 py-0.5 text-[9px] font-semibold text-sky-300">
                      TRADE
                    </span>
                  )}
                </div>
                <div className="text-[11px] text-slate-400">
                  {p.primary_role} ·{" "}
                  <span className={p.is_overseas ? "text-amber-300" : "text-slate-400"}>
                    {p.nationality}
                  </span>
                </div>
              </div>
              <span className="ml-2 shrink-0 font-mono text-[11px] text-emerald-300">
                VORP {p.vorp_overall.toFixed(1)}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
