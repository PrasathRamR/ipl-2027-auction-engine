"use client";

import { useState } from "react";
import type { AuctionResultsSnapshot, SoldResult } from "@/lib/auctionResults";
import { formatINR } from "@/lib/format";

const pageSize = 25;

function BidHistory({ result }: { result: SoldResult }) {
  if (!result.bids.length) return <p className="text-slate-400">{result.note ?? "Only the winning bid could be verified."}</p>;
  return <details>
    <summary className="cursor-pointer text-emerald-300">{result.bids.length} recorded {result.bids.length === 1 ? "bid" : "bids"}</summary>
    {result.note && <p className="mt-1 text-amber-300">
      {result.note}{result.crossCheckSource && <> <a className="underline" href={result.crossCheckSource}>Cross-check</a></>}
    </p>}
    <ol className="mt-1 max-h-56 list-decimal space-y-0.5 overflow-auto pl-7 tabular-nums">
      {result.bids.map(([team, amount], index) => (
        <li key={index}>
          {team} · {formatINR(amount)}
          {index === result.bids.length - 1 && <span className="text-emerald-300"> · Winning bid</span>}
        </li>
      ))}
    </ol>
    {result.bidSource && <a className="mt-1 inline-block underline text-slate-300" href={result.bidSource}>Bid history source</a>}
  </details>;
}

export function AuctionResults({ snapshot, embedded = false }: { snapshot: AuctionResultsSnapshot; embedded?: boolean }) {
  const [query, setQuery] = useState("");
  const [outcome, setOutcome] = useState("");
  const [team, setTeam] = useState("");
  const [set, setSet] = useState("");
  const [page, setPage] = useState(0);
  const sold = snapshot.players.filter((p): p is SoldResult => p.outcome === "sold");
  const historyCount = sold.filter(p => p.bids.length).length;
  const teams = [...new Set(sold.flatMap(p => [p.team, ...p.bids.map(([bidder]) => bidder)]))].sort();
  const sets = [...new Set(snapshot.players.map(p => p.set))].sort((a, b) => a - b);
  const filtered = snapshot.players.filter((p) => {
    return (!outcome || p.outcome === outcome)
      && (!team || (p.outcome === "sold" && (p.team === team || p.bids.some(([bidder]) => bidder === team))))
      && (!set || p.set === Number(set))
      && `${p.name} ${p.country} lot ${p.lot}`.toLowerCase().includes(query.trim().toLowerCase());
  });
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const select = "rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm";
  return (
    <section className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-4" aria-label="Official auction results">
      <div>
        {embedded ? <h2 className="text-xl font-semibold">Player Results &amp; Bid History</h2>
          : <h1 className="text-xl font-semibold">IPL {snapshot.season} Auction Results</h1>}
        {!embedded && <p className="mt-1 text-sm text-slate-300">{new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" }).format(new Date(snapshot.date))} · {sold.length} sold · {snapshot.players.length - sold.length} unsold · {formatINR(sold.reduce((sum, p) => sum + p.priceLakhs, 0))} spent</p>}
        <p className="mt-2 text-xs text-slate-400">Final outcomes come from the IPL. Unsold means no purchase was recorded; it does not mean every player was called. Bid sequences are reported by a separate source ({historyCount}/{sold.length} sales) and cross-checked against the official winner and price. They are not a full broadcast audit.</p>
        <div className="mt-2 flex flex-wrap gap-3 text-xs text-sky-300">
          <a className="underline" href={snapshot.sources.sold}>Official sold list</a>
          <a className="underline" href={snapshot.sources.unsold}>Official unsold list</a>
          <a className="underline" href={snapshot.sources.shortlist}>Updated shortlist</a>
          <a className="underline" href={snapshot.sources.bidding}>Bidding tracker</a>
          <a className="underline" href="/api/auction-results">Results JSON</a>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <input aria-label="Search auction results" placeholder="Search player, country or lot" className={`${select} min-w-0 flex-1`} value={query} onChange={(e) => { setQuery(e.target.value); setPage(0); }} />
        <select aria-label="Filter by auction outcome" value={outcome} className={select} onChange={(e) => { setOutcome(e.target.value); setPage(0); }}>
          <option value="">All outcomes</option><option value="sold">Sold</option><option value="unsold">Unsold</option>
        </select>
        <select aria-label="Filter by participating team" value={team} className={select} onChange={(e) => { setTeam(e.target.value); setPage(0); }}>
          <option value="">All teams</option>{teams.map(code => <option key={code}>{code}</option>)}
        </select>
        <select aria-label="Filter by shortlist set" value={set} className={select} onChange={(e) => { setSet(e.target.value); setPage(0); }}>
          <option value="">All shortlist sets</option>{sets.map(n => <option key={n} value={n}>Set {n}</option>)}
        </select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[560px] text-left text-xs">
          <thead className="text-slate-400"><tr>
            <th scope="col" className="p-2">Player</th><th scope="col" className="p-2">Reserve</th>
            <th scope="col" className="p-2">Official result</th><th scope="col" className="p-2">Bid history in order</th>
          </tr></thead>
          <tbody>{filtered.slice(page * pageSize, (page + 1) * pageSize).map(p =>
            <tr key={p.lot} className="border-t border-slate-800 align-top">
              <th scope="row" className="p-2 font-semibold">{p.name}<div className="font-normal text-slate-400">Lot {p.lot} · Set {p.set} · {p.country}</div></th>
              <td className="p-2 whitespace-nowrap">{formatINR(p.reserveLakhs)}</td>
              <td className="p-2 whitespace-nowrap">{p.outcome === "sold" ? <span className="text-emerald-300">Sold to {p.team} · {formatINR(p.priceLakhs)}</span> : <span className="text-amber-300">Unsold</span>}</td>
              <td className="p-2">{p.outcome === "sold" ? <BidHistory result={p} /> : <span aria-label="Not applicable">—</span>}</td>
            </tr>)}</tbody>
        </table>
      </div>
      {!filtered.length && <p role="status" className="text-sm text-slate-400">No players match these filters.</p>}
      <nav aria-label="Auction results pages" className="flex items-center justify-between text-xs text-slate-300">
        <button className="rounded border border-slate-700 px-2 py-1 disabled:opacity-40" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
        <span>{filtered.length} players · Page {page + 1} of {pages}</span>
        <button className="rounded border border-slate-700 px-2 py-1 disabled:opacity-40" disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>Next</button>
      </nav>
    </section>
  );
}
