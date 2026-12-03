"use client";

import React, { useMemo, useState } from "react";
import { Radio, Search } from "lucide-react";
import type { PlayerView, ScarcityRadarView } from "@/types/auction";
import { ARCHETYPE_LABELS, formatINR } from "@/lib/format";

interface Props {
  scarcity: ScarcityRadarView;
  players: PlayerView[];
  hasActiveLot: boolean;
  onOpenSpecificLot: (playerId: string) => void;
}

export function ScarcityRadar({
  scarcity,
  players,
  hasActiveLot,
  onOpenSpecificLot,
}: Props) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("UPCOMING");
  const [archFilter, setArchFilter] = useState<string>("ALL");

  const filteredPlayers = useMemo(() => {
    return players.filter((p) => {
      if (statusFilter !== "ALL" && p.auction_status !== statusFilter) return false;
      if (archFilter !== "ALL" && !(archFilter in p.tactical_archetypes)) return false;
      if (search && !p.full_name.toLowerCase().includes(search.toLowerCase())) return false;
      return true;
    });
  }, [players, search, statusFilter, archFilter]);

  return (
    <div className="space-y-4">
      {/* Live Inflation & Scarcity Bars */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <Radio className="h-4 w-4 text-rose-400" />
            Live Supply-Scarcity & Market Inflation Radar
          </h3>
          <div className="flex items-center gap-3 font-mono text-xs text-slate-300">
            <span>Liquidity ×{scarcity.liquidity_ratio.toFixed(2)}</span>
            <span>Open Slots: {scarcity.total_open_slots} ({scarcity.total_open_overseas_slots} OS)</span>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
          {scarcity.archetypes.map((item) => {
            const pct = Math.min(100, ((item.inflation_multiplier - 0.75) / 1.1) * 100);
            const hot = item.inflation_multiplier >= 1.25;
            return (
              <div
                key={item.archetype}
                onClick={() =>
                  setArchFilter(archFilter === item.archetype ? "ALL" : item.archetype)
                }
                className={`cursor-pointer rounded-lg border p-2.5 transition ${
                  archFilter === item.archetype
                    ? "border-sky-500/60 bg-sky-950/30"
                    : "border-slate-800/80 bg-slate-950/60 hover:border-slate-700"
                }`}
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-200">
                    {ARCHETYPE_LABELS[item.archetype] || item.archetype}
                  </span>
                  <span
                    className={`font-mono font-bold ${
                      hot ? "text-rose-400" : "text-emerald-300"
                    }`}
                  >
                    ×{item.inflation_multiplier.toFixed(2)}
                  </span>
                </div>
                <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full rounded-full ${
                      hot ? "bg-rose-500" : "bg-sky-400"
                    }`}
                    style={{ width: `${Math.max(8, pct)}%` }}
                  />
                </div>
                <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
                  <span>
                    Pool: {item.remaining_total} ({item.remaining_indian} IND /{" "}
                    {item.remaining_overseas} OS)
                  </span>
                  <span>
                    Neediest: {item.neediest_franchises.join(", ") || "—"}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* 282-Player Pool Explorer */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-100">
            IPL 2027 Shortlist ({filteredPlayers.length} / {players.length})
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-500" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search player..."
                className="rounded-lg border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
            >
              <option value="ALL">All Statuses</option>
              <option value="UPCOMING">Upcoming</option>
              <option value="SOLD">Sold</option>
              <option value="UNSOLD">Unsold</option>
              <option value="ON_HAMMER">On Hammer</option>
            </select>
            {archFilter !== "ALL" && (
              <button
                onClick={() => setArchFilter("ALL")}
                className="rounded-lg border border-sky-500/40 bg-sky-500/15 px-2.5 py-1.5 text-xs text-sky-300"
              >
                Clear {ARCHETYPE_LABELS[archFilter]} ×
              </button>
            )}
          </div>
        </div>

        <div className="max-h-72 overflow-y-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead className="sticky top-0 bg-slate-900 text-[11px] uppercase text-slate-400">
              <tr className="border-b border-slate-800">
                <th className="py-2 pr-2">Lot</th>
                <th className="px-2 py-2">Player</th>
                <th className="px-2 py-2">Set</th>
                <th className="px-2 py-2">Role</th>
                <th className="px-2 py-2 text-right">VORP</th>
                <th className="px-2 py-2 text-right">Base</th>
                <th className="px-2 py-2 text-right">Status / Sale</th>
                <th className="py-2 pl-2 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {filteredPlayers.slice(0, 80).map((p) => (
                <tr key={p.id} className="hover:bg-slate-800/40">
                  <td className="py-1.5 pr-2 font-mono text-slate-400">
                    #{p.lot_number}
                  </td>
                  <td className="px-2 py-1.5 font-medium text-slate-100">
                    {p.full_name}{" "}
                    <span className="text-[10px] text-slate-400">
                      ({p.is_overseas ? p.nationality.slice(0, 3).toUpperCase() : "IND"})
                    </span>
                  </td>
                  <td className="px-2 py-1.5 font-mono text-slate-400">
                    {p.set_code}
                  </td>
                  <td className="px-2 py-1.5 text-slate-300">{p.primary_role}</td>
                  <td className="px-2 py-1.5 text-right font-mono text-emerald-300">
                    {p.metrics.vorp_overall.toFixed(1)}
                  </td>
                  <td className="px-2 py-1.5 text-right font-mono text-slate-300">
                    {formatINR(p.base_price_lakhs)}
                  </td>
                  <td className="px-2 py-1.5 text-right font-mono">
                    {p.auction_status === "SOLD" ? (
                      <span className="text-emerald-300">
                        {p.sold_to_franchise} · {formatINR(p.sold_price_lakhs)}
                      </span>
                    ) : (
                      <span className="text-slate-400">{p.auction_status}</span>
                    )}
                  </td>
                  <td className="py-1.5 pl-2 text-right">
                    {!hasActiveLot &&
                      (p.auction_status === "UPCOMING" ||
                        p.auction_status === "RECALLED") && (
                        <button
                          onClick={() => onOpenSpecificLot(p.id)}
                          className="rounded bg-slate-800 px-2 py-0.5 text-[11px] font-medium text-emerald-300 hover:bg-emerald-600 hover:text-white"
                        >
                          Open
                        </button>
                      )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
