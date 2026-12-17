import Link from "next/link";
import { Shield } from "lucide-react";
import { AuctionResults } from "@/components/AuctionResults";
import { summarizeAuction, type AuctionResultsSnapshot } from "@/lib/auctionResults";
import { formatINR } from "@/lib/format";
import archive from "@/data/auction_results_2027.json";
import close from "@/data/auction_team_results_2027.json";

const snapshot = archive as AuctionResultsSnapshot;
const official = summarizeAuction(snapshot.players);

export default function WarRoomPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-950/90">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4 px-4 py-4">
          <div className="flex items-center gap-3">
            <div className="rounded-lg bg-emerald-500/15 p-2 text-emerald-400 ring-1 ring-emerald-500/40">
              <Shield className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-white">IPL 2027 Auction War Room</h1>
              <p className="text-xs text-slate-400">16 December 2026 · ITC Grand Goa</p>
            </div>
          </div>
          <nav aria-label="War Room views" className="flex flex-wrap items-center gap-2 text-xs">
            <span aria-current="page" className="rounded-lg bg-emerald-600 px-3 py-2 font-semibold text-white">Official Results</span>
            <a href="#player-results" className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 font-semibold text-slate-200 hover:text-white">Find a player</a>
            <Link href="/forecast-evaluation" className="rounded-lg border border-emerald-700 bg-emerald-950 px-3 py-2 font-semibold text-emerald-200 hover:text-white">Forecast vs Results</Link>
            <Link href="/war-room/live" className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 font-semibold text-slate-200 hover:text-white">Live &amp; Replay</Link>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-[1600px] space-y-5 px-4 py-5">
        <section aria-labelledby="outcome-title">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 id="outcome-title" className="text-base font-semibold">Official Auction Dashboard</h2>
            <span className="rounded-full bg-emerald-500/15 px-2.5 py-1 text-xs font-medium text-emerald-300">Auction complete · {snapshot.players.length} lots</span>
          </div>
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <dt className="text-xs text-slate-400">Players sold</dt><dd className="text-xl font-bold text-emerald-300">{official.sold}</dd>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <dt className="text-xs text-slate-400">Players unsold</dt><dd className="text-xl font-bold text-amber-300">{official.unsold}</dd>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <dt className="text-xs text-slate-400">Auction spend</dt><dd className="text-xl font-bold">{formatINR(official.spendLakhs)}</dd>
            </div>
            {official.topSale && <div className="rounded-lg border border-slate-800 bg-slate-900 p-3">
              <dt className="text-xs text-slate-400">Top sale</dt>
              <dd className="font-bold">{official.topSale.name}</dd>
              <dd className="text-xs text-sky-300">{official.topSale.team} · {formatINR(official.topSale.priceLakhs)}</dd>
            </div>}
          </dl>
        </section>

        <section aria-labelledby="teams-title" className="space-y-3">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="teams-title" className="text-base font-semibold">Franchise Results</h2>
            <a href={close.source} className="text-xs text-sky-300 underline">Official team purses and squad totals</a>
          </div>
          <div className="grid grid-cols-2 items-start gap-2 sm:grid-cols-3 xl:grid-cols-5">
            {close.teams.map(team => <article key={team.code} className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-2.5 text-sm" aria-label={team.name}>
              <span className="font-bold">{team.code}</span> <span className="text-slate-400">· {team.playersBought} bought</span>
              <dl className="mt-2 grid grid-cols-2 gap-2 text-xs">
                <div><dt className="text-slate-400">Auction spend</dt><dd className="font-mono">{formatINR(team.auctionSpendLakhs)}</dd></div>
                <div><dt className="text-slate-400">Purse left</dt><dd className="font-mono text-emerald-300">{formatINR(team.purseRemainingLakhs)}</dd></div>
                <div className="col-span-2"><dt className="sr-only">Official squad size</dt><dd className="text-slate-400">{team.squadSize} players · {team.overseas} overseas</dd></div>
              </dl>
              <details className="mt-2 border-t border-slate-800 pt-1.5">
                <summary className="cursor-pointer text-xs text-sky-300">View purchases</summary>
                <ul className="divide-y divide-slate-800 text-xs">
                  {official.purchases.get(team.code)?.map(p => <li key={p.lot} className="flex justify-between gap-2 py-1">
                    <span>{p.name}</span><span className="shrink-0 tabular-nums text-slate-300">{formatINR(p.priceLakhs)}</span>
                  </li>)}
                </ul>
              </details>
            </article>)}
          </div>
        </section>
        <div id="player-results">
          <AuctionResults snapshot={snapshot} embedded />
        </div>
      </main>
    </div>
  );
}
