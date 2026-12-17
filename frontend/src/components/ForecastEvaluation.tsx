"use client";

import { useMemo, useState } from "react";
import type { AuditRow, ForecastAudit, Outlook } from "@/lib/forecastAudit";
import { formatINR } from "@/lib/format";

type Filter = "all" | "sales" | "inside" | "outside" | "unsold" | "not-final" | "no-forecast";
type Order = "lot" | "error" | "miss";
const PAGE_SIZE = 25;
const select = "rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm";
const percent = (n: number, d: number) => d ? `${(100 * n / d).toFixed(1)}%` : "—";
const compactINR = (v: number | null) => formatINR(v === null ? null : Math.round(v * 100) / 100);
const signed = (n: number) => `${n > 0 ? "+" : ""}${formatINR(n)}`;

function Metric({ name, value, note }: { name: string; value: string; note: string }) {
  return <article className="rounded-lg border border-slate-800 bg-slate-900 p-3">
    <h2 className="text-xs font-medium text-slate-400">{name}</h2>
    <p className="mt-1 text-xl font-bold text-emerald-300">{value}</p>
    <p className="mt-1 text-xs text-slate-300">{note}</p>
  </article>;
}

function included(row: AuditRow, filter: Filter) {
  switch (filter) {
    case "all": return true;
    case "sales": return row.comparison !== null;
    case "inside": return row.comparison?.position === "Inside band";
    case "outside": return !!row.comparison && row.comparison.position !== "Inside band";
    case "unsold": return row.actual?.outcome === "unsold";
    case "not-final": return row.kind === "not-final";
    case "no-forecast": return row.kind === "no-forecast";
  }
}

export function ForecastEvaluation({ audit, commit, maxWidth, source }: {
  audit: ForecastAudit;
  commit: string;
  maxWidth: number;
  source: string;
}) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [order, setOrder] = useState<Order>("error");
  const [page, setPage] = useState(0);
  const { rows, stats: s } = audit;
  const u = s.matrix["Likely unsold"];
  const likelyUnsold = u.sold + u.unsold;
  const filtered = useMemo(() => rows.filter(r =>
    included(r, filter) && `${r.name} lot ${r.lot} ${r.actual?.outcome === "sold" ? r.actual.team : ""}`.toLowerCase().includes(query.trim().toLowerCase()),
  ).sort((a, b) => {
    if (order === "lot") return a.lot - b.lot || a.name.localeCompare(b.name);
    const value = (row: AuditRow) => row.comparison
      ? (order === "error" ? Math.abs(row.comparison.error) : row.comparison.missBy) : -1;
    return value(b) - value(a) || a.lot - b.lot;
  }), [filter, order, query, rows]);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const rankedOutlooks: Outlook[] = ["Likely sold", "Uncertain", "Likely unsold"];

  return <div className="space-y-5">
    <header>
      <h1 className="text-2xl font-bold">Forecast vs Results</h1>
      <p className="mt-1 text-sm text-slate-300">IPL 2027 auction · 16 December 2026</p>
      <p className="mt-2 text-xs text-slate-400">
        Compared {s.matched} matched lots using the <a className="text-sky-300 underline" href={`https://github.com/PrasathRamR/ipl-2027-auction-engine/commit/${commit}`}>frozen pre-auction forecast</a> and <a className="text-sky-300 underline" href={source}>official IPL results</a>.
        {" "}{s.noForecast} final lots without matching forecasts and {s.notFinal} forecasts without matching final lots are shown separately and excluded from scoring.
      </p>
    </header>
    <section aria-label="Forecast scorecard" className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
      <Metric name="Price-band coverage" value={percent(s.hits, s.sales)}
        note={`${s.hits}/${s.sales} matched sales inside the forecast band (max ${formatINR(maxWidth)} wide).`} />
      <Metric name="Median price error" value={compactINR(s.medianAbsError)}
        note={`Absolute error from the forecast center. Mean: ${compactINR(s.meanAbsError)}.`} />
      <Metric name="Likely-unsold precision" value={percent(u.unsold, likelyUnsold)}
        note={`${u.unsold}/${likelyUnsold} flagged players went unbought; ${percent(s.unbought, s.matched)} unbought overall.`} />
      <Metric name="Opening top-three team overlap" value={percent(s.topThree, s.sales)}
        note={`${s.topThree}/${s.sales} winners appeared in the opening shortlist. First-ranked: ${s.topOne}/${s.sales}.`} />
    </section>
    <section aria-labelledby="outlook-title" className="grid gap-4 rounded-lg border border-slate-800 bg-slate-900 p-4 lg:grid-cols-2">
      <div>
        <h2 id="outlook-title" className="font-semibold">Sale outlook vs. actual outcome</h2>
        <table className="mt-2 w-full text-left text-xs">
          <thead className="text-slate-400"><tr><th scope="col">Forecast</th><th scope="col">Sold</th><th scope="col">Unsold</th></tr></thead>
          <tbody>{rankedOutlooks.map(label => <tr key={label} className="border-t border-slate-800">
            <th scope="row" className="py-2 font-normal">{label}</th>
            <td className="tabular-nums">{s.matrix[label].sold}</td>
            <td className="tabular-nums">{s.matrix[label].unsold}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <div className="space-y-2 text-xs text-slate-300">
        <h2 className="text-base font-semibold text-slate-100">How to read the scorecard</h2>
        <p><strong>{s.above} sales cleared the upper bound; {s.below} fell below the lower bound.</strong> Price bands and price errors are scored only when a matched player sold. The signed error is actual price minus the forecast center.</p>
        <p>Unsold means no purchase was recorded; some players may not have been called. “Uncertain” remains a separate forecast category.</p>
        <p>The team shortlist was calculated from opening squads, purses, and role needs before bidding. Overlap is not live team-prediction accuracy.</p>
      </div>
    </section>
    <section aria-labelledby="comparison-title" className="space-y-3 rounded-lg border border-slate-800 bg-slate-900 p-4">
      <h2 id="comparison-title" className="text-lg font-semibold">Player-by-player comparison</h2>
      <div className="flex flex-wrap gap-2">
        <input aria-label="Search comparison" placeholder="Search player, lot or winning team" className={`${select} min-w-0 flex-1`} value={query} onChange={e => { setQuery(e.target.value); setPage(0); }} />
        <select aria-label="Filter forecast comparison" className={select} value={filter} onChange={e => { setFilter(e.target.value as Filter); setPage(0); }}>
          <option value="all">All players</option><option value="sales">Matched sales</option>
          <option value="inside">Inside price band</option><option value="outside">Outside price band</option>
          <option value="unsold">Officially unsold</option><option value="no-forecast">Final lot, no forecast</option><option value="not-final">Forecast, no final match</option>
        </select>
        <select aria-label="Sort comparison" className={select} value={order} onChange={e => { setOrder(e.target.value as Order); setPage(0); }}>
          <option value="error">Largest center error</option><option value="miss">Largest band miss</option><option value="lot">Lot number</option>
        </select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[790px] text-left text-xs">
          <thead className="text-slate-400"><tr>
            {["Player / lot", "Sale outlook", "Forecast band / center", "Official result", "Price comparison", "Opening team shortlist"].map(label => <th scope="col" key={label} className="p-2">{label}</th>)}
          </tr></thead>
          <tbody>
            {filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map(r => (
              <tr key={`${r.kind}-${r.lot}`} className="border-t border-slate-800 align-top">
                <th scope="row" className="p-2">{r.name}<div className="font-normal text-slate-400">Lot {r.lot}</div></th>
                <td className="p-2">{r.outlook ?? "No pre-auction forecast"}</td>
                <td className="p-2">{r.forecast ? <>
                  <span className="whitespace-nowrap">{formatINR(r.forecast.band[1])} to {formatINR(r.forecast.band[2])}</span>
                  <div className="text-slate-400">Center {formatINR(r.forecast.band[0])}</div>
                </> : "—"}</td>
                <td className="p-2">{r.actual?.outcome === "sold" ? <span className="whitespace-nowrap">{r.actual.team} · {formatINR(r.actual.priceLakhs)}</span>
                  : r.actual?.outcome === "unsold" ? "Unsold" : "No match on final list"}</td>
                <td className="p-2">{r.comparison ? <>
                  <span className={r.comparison.position === "Inside band" ? "text-emerald-300" : "text-amber-300"}>{r.comparison.position}</span>
                  {r.comparison.missBy > 0 && <span className="text-slate-300"> by {formatINR(r.comparison.missBy)}</span>}
                  <div className="text-slate-400">{signed(r.comparison.error)} vs. center</div>
                </> : "Not scored"}</td>
                <td className="p-2">{r.forecast ? r.forecast.openingTeams.join(" · ") || "No eligible opening fit" : "—"}
                  {r.comparison && <div className="text-slate-400">{r.comparison.teamRank ? `Winner ranked #${r.comparison.teamRank}` : "Winner not in shortlist"}</div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!filtered.length && <p role="status" className="text-sm text-slate-400">No players match these filters.</p>}
      <nav aria-label="Comparison pages" className="flex items-center justify-between text-xs text-slate-300">
        <button className="rounded border border-slate-700 px-2 py-1 disabled:opacity-40" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
        <span>{filtered.length} rows · Page {page + 1} of {pages}</span>
        <button className="rounded border border-slate-700 px-2 py-1 disabled:opacity-40" disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>Next</button>
      </nav>
    </section>
  </div>;
}
