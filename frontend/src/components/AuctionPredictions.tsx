"use client";

import { useEffect, useState } from "react";
import type { FranchiseStateView, PlayerView } from "@/types/auction";
import { matchForecast, shortlist, type AuctionForecast } from "@/lib/engine/forecast";
import { formatINR } from "@/lib/format";

const PAGE_SIZE = 20;
const range = (low: number, high: number) =>
  low === high ? formatINR(low) : `${formatINR(low)} – ${formatINR(high)}`;

export function AuctionPredictions({ players, franchises }: {
  players: PlayerView[];
  franchises: FranchiseStateView[];
}) {
  const [forecast, setForecast] = useState<AuctionForecast | null>(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [search, setSearch] = useState("");
  const [team, setTeam] = useState("");
  const [page, setPage] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/forecasts", { signal: controller.signal }).then((response) => {
      if (!response.ok) throw new Error("Forecast request failed");
      return response.json();
    }).then(setForecast).catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, [attempt]);
  if (error) return <p role="alert" className="text-sm text-amber-300">Forecasts could not load.{" "}
    <button className="underline" onClick={() => { setError(false); setAttempt(attempt + 1); }}>Retry</button></p>;
  if (!forecast) return <p role="status" className="text-sm text-slate-400">Loading auction forecasts…</p>;

  const query = search.trim().toLowerCase();
  const candidates = players.filter((p) => `${p.full_name} ${p.nationality} ${p.primary_role.replaceAll("_", " ")} ${p.set_code}`.toLowerCase().includes(query))
    .sort((a, b) => a.lot_number - b.lot_number)
    .map((player) => {
      const lot = matchForecast(player, forecast);
      return { player, lot, fits: lot ? shortlist(player, lot, forecast.teams, franchises) : [] };
    }).filter(({ fits }) => !team || fits.some((f) => f.code === team));
  const pages = Math.max(1, Math.ceil(candidates.length / PAGE_SIZE));
  const currentPage = Math.min(page, pages - 1);
  const bt = forecast.backtest;
  const percentage = (hits: number) => `${(100 * hits / bt.n_sold).toFixed(1)}%`;
  return (
    <section className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-4" aria-label="Auction predictions">
      <div>
        <h2 className="text-lg font-semibold">Auction Predictions</h2>
        <p className="mt-1 text-xs text-slate-300">Price ranges assume the player sells. The team shortlist uses live squad needs, legal bid limits and past buying patterns. It shows fit, not confirmed interest or win probabilities.</p>
      </div>
      <details className="rounded-lg bg-slate-950 p-3 text-xs text-slate-300">
        <summary className="cursor-pointer font-semibold">Read the {bt.season} backtest</summary>
        <p className="mt-2">Among {bt.n_sold} sold players, the typical range covered {bt.typical_hits} ({percentage(bt.typical_hits)}) with median width {formatINR(bt.typical_median_width_lakhs)}. The wider range covered {bt.wide_hits} ({percentage(bt.wide_hits)}) with median width {formatINR(bt.wide_median_width_lakhs)}. Past coverage is not a guarantee for 2027.</p>
        <p className="mt-2">Historical buying patterns alone found the winner in the top three for {bt.historical_team_top3_hits} sales ({percentage(bt.historical_team_top3_hits)}). The live squad-fit overlay has not been backtested. No sale probability is estimated.</p>
      </details>
      <div className="flex flex-wrap gap-3">
        <input aria-label="Search forecasts" placeholder="Search name, country, role or set" value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(0); }}
          className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm" />
        <select aria-label="Filter by team shortlist" value={team}
          onChange={(e) => { setTeam(e.target.value); setPage(0); }}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm">
          <option value="">All teams</option>
          {forecast.teams.map((code) => <option key={code}>{code}</option>)}
        </select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[690px] text-left text-xs">
          <thead className="text-slate-400"><tr>
            <th scope="col" className="p-2">Player / reserve</th>
            <th scope="col" className="p-2">Typical range</th>
            <th scope="col" className="p-2">Wider range</th>
            <th scope="col" className="p-2">Top team fits / affordable typical range</th>
          </tr></thead>
          <tbody>
            {candidates.slice(currentPage * PAGE_SIZE, (currentPage + 1) * PAGE_SIZE).map(({ player, lot, fits }) => (
              <tr key={player.id} className="border-t border-slate-800 align-top">
                <th scope="row" className="p-2 font-semibold">{player.full_name}
                  <div className="font-normal text-slate-400">Lot {player.lot_number} · {formatINR(player.base_price_lakhs)}</div>
                </th>
                {lot ? <>
                  <td className="p-2 whitespace-nowrap">{range(lot.price[1], lot.price[2])}</td>
                  <td className="p-2 whitespace-nowrap text-slate-400">{range(lot.price[3], lot.price[4])}</td>
                  <td className="p-2">
                    {player.auction_status === "SOLD" ? <span>Sold to {player.sold_to_franchise} for {formatINR(player.sold_price_lakhs)}</span>
                    : player.auction_status === "UNSOLD" ? <span>Unsold</span>
                    : fits.length ? <ul className="space-y-1">
                      {fits.map((f) => <li key={f.code}><strong>{f.code}</strong>{" "}
                        <span className="text-slate-300">{f.typical ? range(f.typical[0], f.typical[1]) : `Cap ${formatINR(f.cap)}, below typical range`}</span></li>)}
                    </ul> : <span className="text-slate-400">No eligible team at reserve</span>}
                  </td>
                </> : <td colSpan={3} className="p-2 text-slate-400">No forecast matching the current lot</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!candidates.length && <p className="text-sm text-slate-400">No players match these filters.</p>}
      <div className="flex items-center justify-between text-xs text-slate-300">
        <button className="rounded border border-slate-700 px-2 py-1 disabled:opacity-40" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</button>
        <span>{candidates.length} players · Page {currentPage + 1} of {pages}</span>
        <button className="rounded border border-slate-700 px-2 py-1 disabled:opacity-40" disabled={currentPage + 1 >= pages} onClick={() => setPage(currentPage + 1)}>Next</button>
      </div>
    </section>
  );
}
