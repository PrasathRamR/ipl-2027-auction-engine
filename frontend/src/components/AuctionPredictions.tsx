"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { FranchiseStateView, PlayerView } from "@/types/auction";
import { matchForecast, predictedOutcome, shortlist, type AuctionForecast, type LotForecast } from "@/lib/engine/forecast";
import { ARCHETYPE_LABELS, formatINR } from "@/lib/format";
import config from "@/data/ipl_2027_config.json";

const PAGE_SIZE = 20;
const range = (low: number, high: number) =>
  low === high ? formatINR(low) : `${formatINR(low)} – ${formatINR(high)}`;

function ForecastReason({ lot, maxWidth }: { lot: LotForecast; maxWidth: number }) {
  const { reason, band } = lot;
  return <details className="mt-1 max-w-[330px] text-slate-400">
    <summary className="cursor-pointer text-emerald-300">Why this range?</summary>
    <p className="mt-1">
      The model uses a {formatINR(lot.base)} reserve, set {reason.group}, age {reason.age},
      and this player’s profile: {reason.capped ? "capped" : "uncapped"}, {reason.overseas ? "overseas" : "Indian"} {reason.role.toLowerCase().replaceAll("_", " ")}.
      {" "}{reason.previous_sale
        ? `Last matched auction sale: ${formatINR(reason.previous_sale[1])} in ${reason.previous_sale[0]}.`
        : "No matching earlier auction sale in the training seasons."}
    </p>
    {reason.peer_count > 0 && <p className="mt-1">
      In past mini-auctions, {reason.peer_sold} of {reason.peer_count} comparable players were bought
      {reason.peer_median_lakhs !== null && <>; their median winning bid was {formatINR(reason.peer_median_lakhs)}</>}.
      Comparables have a similar reserve and the same role, capped status and overseas status.
    </p>}
    <p className="mt-1">{band[1] === lot.base && "The reserve sets the lower bound. "}
      {band[2] - band[1] === maxWidth && "The ₹2 crore cap limits this range. "}
      This range applies only if the player sells.</p>
  </details>;
}

export function AuctionPredictions({ players, franchises }: {
  players: PlayerView[];
  franchises: FranchiseStateView[];
}) {
  const [forecast, setForecast] = useState<AuctionForecast | null>(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [search, setSearch] = useState("");
  const [team, setTeam] = useState("");
  const [outcomeFilter, setOutcomeFilter] = useState("");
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
      return { player, lot, outcome: lot ? predictedOutcome(lot, forecast) : null, fits: lot ? shortlist(player, lot, franchises, config.ideal_starter_targets) : [] };
    }).filter(({ fits, outcome }) => (!team || fits.some((f) => f.code === team)) && (!outcomeFilter || outcome === outcomeFilter));
  const pages = Math.max(1, Math.ceil(candidates.length / PAGE_SIZE));
  const currentPage = Math.min(page, pages - 1);
  const bt = forecast.backtest;
  const percentage = (hits: number, total: number) => total ? `${(100 * hits / total).toFixed(1)}%` : "—";
  return (
    <section className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-4" aria-label="Auction predictions">
      <div>
        <h2 className="text-lg font-semibold">Auction Predictions</h2>
        <p className="mt-1 text-xs text-slate-300">Every price range is at most ₹2 crore wide and assumes the player sells. “Likely unsold” means the model expects no purchase, including players who may not be called. Team fits rank live role gaps first. Only legal bidders with a matching gap are shown; previous teams get no preference.</p>
        <p className="mt-1 text-xs text-slate-400">This view uses the live war-room state, including simulations. <Link className="text-sky-300 underline" href="/auction-results">View official results and bid histories</Link>.</p>
      </div>
      <details className="rounded-lg bg-slate-950 p-3 text-xs text-slate-300">
        <summary className="cursor-pointer font-semibold">Read the {bt.season} backtest</summary>
        <p className="mt-2">Among {bt.n_sold} sales, the price range covered {bt.band_hits} ({percentage(bt.band_hits, bt.n_sold)}); median width was {formatINR(bt.band_median_width_lakhs)}. This is measured with the ₹2 crore cap.</p>
        <p className="mt-2">Of {bt.n_shortlisted} shortlisted players, {bt.likely_unsold_calls} were flagged likely unsold; {bt.likely_unsold_correct} went unbought ({percentage(bt.likely_unsold_correct, bt.likely_unsold_calls)}). These are historical results, not guarantees. Team fits are not validated winner predictions.</p>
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
        <select aria-label="Filter by predicted outcome" value={outcomeFilter}
          onChange={(e) => { setOutcomeFilter(e.target.value); setPage(0); }}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm">
          <option value="">All outcomes</option>
          {["Likely sold", "Uncertain", "Likely unsold"].map((label) => <option key={label}>{label}</option>)}
        </select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[690px] text-left text-xs">
          <thead className="text-slate-400"><tr>
            <th scope="col" className="p-2">Player / reserve</th>
            <th scope="col" className="p-2">Pre-auction outlook</th>
            <th scope="col" className="p-2">Price if sold</th>
            <th scope="col" className="p-2">Teams that need this role</th>
          </tr></thead>
          <tbody>
            {candidates.slice(currentPage * PAGE_SIZE, (currentPage + 1) * PAGE_SIZE).map(({ player, lot, fits, outcome }) => (
              <tr key={player.id} className="border-t border-slate-800 align-top">
                <th scope="row" className="p-2 font-semibold">{player.full_name}
                  <div className="font-normal text-slate-400">Lot {player.lot_number} · {formatINR(player.base_price_lakhs)}</div>
                </th>
                {lot ? <>
                  <td className="p-2 whitespace-nowrap">
                    <span className={outcome === "Likely unsold" ? "font-semibold text-amber-300" : "font-semibold text-slate-200"}>{outcome}</span>
                  </td>
                  <td className="p-2">
                    <span className="whitespace-nowrap">{range(lot.band[1], lot.band[2])}</span>
                    <ForecastReason lot={lot} maxWidth={forecast.max_width_lakhs} />
                  </td>
                  <td className="p-2">
                    {player.auction_status === "SOLD" ? <span>Sold to {player.sold_to_franchise} for {formatINR(player.sold_price_lakhs)}</span>
                    : player.auction_status === "UNSOLD" ? <span>Unsold</span>
                    : fits.length ? <ul className="space-y-1">
                      {fits.map((f) => <li key={f.code}><strong>{f.code}</strong>{" "}
                        <span className="text-slate-300">{f.affordableBand ? range(f.affordableBand[0], f.affordableBand[1]) : `Cap ${formatINR(f.cap)}, below forecast range`}</span>
                        <div className="text-slate-400">{f.needs.slice(0, 2).map((n) =>
                          `${ARCHETYPE_LABELS[n.role] ?? n.role}: ${Math.max(1, Math.round(n.deficit * 100))}% below target`
                        ).join(" · ")}</div>
                      </li>)}
                    </ul> : <span className="text-slate-400">No eligible team with a matching squad gap</span>}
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
