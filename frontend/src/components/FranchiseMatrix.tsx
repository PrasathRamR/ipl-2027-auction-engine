"use client";

import React from "react";
import type { FranchiseStateView } from "@/types/auction";
import { ARCHETYPE_SHORT, formatINR, gapCellColor } from "@/lib/format";

const ARCHETYPES = Object.keys(ARCHETYPE_SHORT);

interface Props {
  franchises: FranchiseStateView[];
  selectedFranchise: string;
  onSelectFranchise: (code: string) => void;
}

export function FranchiseMatrix({
  franchises,
  selectedFranchise,
  onSelectFranchise,
}: Props) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-100">
            10-Franchise Purse, Slots & Squad Gap Heatmap
          </h3>
          <p className="text-xs text-slate-400">
            Click any franchise row to switch your war-room optimization perspective. Red/Amber = urgent role gap.
          </p>
        </div>
        <div className="flex items-center gap-2 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded bg-rose-500/60" /> High Gap
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded bg-amber-500/50" /> Medium
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded bg-emerald-500/40" /> Covered
          </span>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
              <th className="py-2 pr-3">Team</th>
              <th className="px-2 py-2 text-right">Purse</th>
              <th className="px-2 py-2 text-right">Slots</th>
              <th className="px-2 py-2 text-right">OS</th>
              <th className="px-2 py-2 text-right">Max IND</th>
              {ARCHETYPES.map((arch) => (
                <th key={arch} className="px-1 py-2 text-center font-mono">
                  {ARCHETYPE_SHORT[arch]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {franchises.map((f) => {
              const isSelected = f.code === selectedFranchise;
              return (
                <tr
                  key={f.code}
                  onClick={() => onSelectFranchise(f.code)}
                  className={`cursor-pointer transition ${
                    isSelected
                      ? "bg-emerald-950/35 ring-1 ring-inset ring-emerald-500/40"
                      : "hover:bg-slate-800/50"
                  }`}
                >
                  <td className="py-2 pr-3">
                    <div className="flex items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: f.primary_color }}
                      />
                      <span className="font-mono font-bold text-white">
                        {f.code}
                      </span>
                      {isSelected && (
                        <span className="rounded bg-emerald-500/20 px-1 py-0.5 text-[10px] font-semibold text-emerald-300">
                          WAR ROOM
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-2 py-2 text-right font-mono font-semibold tabular-nums text-white">
                    {formatINR(f.remaining_purse_lakhs)}
                  </td>
                  <td className="px-2 py-2 text-right font-mono tabular-nums text-slate-300">
                    {f.squad_count}/25
                  </td>
                  <td className="px-2 py-2 text-right font-mono tabular-nums text-amber-300">
                    {f.overseas_count}/8
                  </td>
                  <td className="px-2 py-2 text-right font-mono tabular-nums text-slate-300">
                    {formatINR(f.max_legal_bid_indian_lakhs)}
                  </td>
                  {ARCHETYPES.map((arch) => {
                    const urg = f.archetype_gap_urgency?.[arch] ?? 0;
                    return (
                      <td key={arch} className="px-1 py-1.5 text-center">
                        <div
                          className={`mx-auto w-9 rounded border py-0.5 font-mono text-[10px] font-semibold tabular-nums ${gapCellColor(
                            urg
                          )}`}
                          title={`${f.code} ${arch}: urgency ${(urg * 100).toFixed(0)}%`}
                        >
                          {(urg * 100).toFixed(0)}
                        </div>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
