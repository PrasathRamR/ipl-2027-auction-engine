"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Shield, Wifi, WifiOff } from "lucide-react";
import { useAuctionStream } from "@/hooks/useAuctionStream";
import { LivePodiumHUD } from "@/components/LivePodiumHUD";
import { FranchiseMatrix } from "@/components/FranchiseMatrix";
import { ScarcityRadar } from "@/components/ScarcityRadar";
import { SquadViewer } from "@/components/SquadViewer";
import { AuctionPredictions } from "@/components/AuctionPredictions";
import { OperatorConsole } from "@/components/OperatorConsole";
import { ReplayControls } from "@/components/ReplayControls";
import { formatINR } from "@/lib/format";

export default function WarRoomPage() {
  const {
    franchise,
    switchFranchise,
    userName,
    nameReady,
    setUserName,
    state,
    players,
    connected,
    error,
    toasts,
    clearError,
    replayStatus,
    commands,
  } = useAuctionStream("RCB");

  const [tab, setTab] = useState<"matrix" | "squad" | "scarcity" | "predictions">("matrix");
  const [nameInput, setNameInput] = useState("");
  const [editingName, setEditingName] = useState(false);

  const showNameModal = nameReady && (!userName || editingName);
  const selectedFranchiseObj = state?.franchises.find((f) => f.code === franchise);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Name-Only Multiplayer Join Modal */}
      {showNameModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/85 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-slate-700 bg-slate-900 p-6 shadow-2xl">
            <h2 className="text-lg font-bold text-white">
              Join Shared IPL 2027 War Room
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Single shared pool — enter your name so teammates see every change you make live.
            </p>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!nameInput.trim()) return;
                setUserName(nameInput);
                setEditingName(false);
              }}
              className="mt-4 space-y-3"
            >
              <input
                type="text"
                required
                maxLength={40}
                value={nameInput}
                onChange={(e) => setNameInput(e.target.value)}
                placeholder="Your name (e.g. Prasath)"
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
              />
              <button
                type="submit"
                className="w-full rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-500"
              >
                Enter Shared Auction Room →
              </button>
            </form>
            <Link href="/" className="mt-3 inline-block text-xs text-sky-300 underline">Back to Official War Room</Link>
          </div>
        </div>
      )}

      {/* Live Teammate Action Toasts */}
      <div className="pointer-events-none fixed bottom-4 right-4 z-40 flex flex-col gap-2">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="rounded-lg border border-slate-700 bg-slate-900/95 px-3.5 py-2 text-xs text-slate-100 shadow-xl"
          >
            <strong className="text-emerald-300">{t.actor}</strong> {t.text}
          </div>
        ))}
      </div>

      {/* Top Bar */}
      <header className="sticky top-0 z-20 border-b border-slate-800 bg-slate-950/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/40">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white">
                IPL 2027 War Room · Live & Replay
              </h1>
              <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
                <span>Shared session · not official auction results</span>
                <span>•</span>
                <span className="font-mono">SEQ #{state?.seq_id ?? 0}</span>
                <span>•</span>
                <span
                  className={`inline-flex items-center gap-1 font-medium ${
                    connected ? "text-emerald-400" : "text-rose-400"
                  }`}
                >
                  {connected ? (
                    <>
                      <Wifi className="h-3 w-3" /> Live Sync
                    </>
                  ) : (
                    <>
                      <WifiOff className="h-3 w-3" /> Syncing...
                    </>
                  )}
                </span>
                {state?.storage_mode && (
                  <>
                    <span>•</span>
                    <span
                      className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${
                        state.storage_mode === "upstash_redis"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {state.storage_mode === "upstash_redis"
                        ? "Shared Cloud Redis"
                        : "Local Store"}
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              onClick={() => {
                setNameInput(userName);
                setEditingName(true);
              }}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:border-emerald-500/60"
            >
              You: <span className="font-semibold text-white">{userName || "Guest"}</span>
            </button>

            <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5">
              <span className="text-[11px] font-semibold uppercase text-slate-400">
                War Room:
              </span>
              <select
                value={franchise}
                onChange={(e) => switchFranchise(e.target.value)}
                className="bg-transparent font-mono text-sm font-bold text-emerald-300 focus:outline-none"
              >
                {(state?.franchises || []).map((f) => (
                  <option
                    key={f.code}
                    value={f.code}
                    className="bg-slate-900 text-slate-100"
                  >
                    {f.code} ({formatINR(f.remaining_purse_lakhs)})
                  </option>
                ))}
              </select>
            </div>

            <ReplayControls
              status={replayStatus}
              onStart={commands.startReplay}
              onPause={commands.pauseReplay}
              onStep={commands.stepReplay}
              onReset={commands.resetReplay}
            />
          </div>
        </div>

        {/* Multiplayer Presence Bar */}
        <div className="border-t border-slate-800/80 bg-slate-900/60">
          <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-2 px-4 py-1.5 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[10px] font-semibold uppercase tracking-wider text-emerald-400">
                ● Shared Pool Live
              </span>
              <span className="font-mono text-[11px] text-slate-400">
                {(state?.online_users || []).length} online
              </span>
              {(state?.online_users || []).map((u) => (
                <span
                  key={u.client_id}
                  className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-950 px-2.5 py-0.5 text-[11px]"
                >
                  <span className="font-semibold text-slate-100">{u.user_name}</span>
                  <span className="font-mono text-[10px] text-slate-400">
                    {u.war_room_franchise}
                  </span>
                </span>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-400">
              {Object.entries(state?.user_contributions || {}).map(([name, cnt]) => (
                <span
                  key={name}
                  className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300"
                >
                  {name}: {cnt}
                </span>
              ))}
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-[1600px] space-y-4 px-4 py-4">
        {error && (
          <div className="flex items-center justify-between rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-2 text-xs text-rose-200">
            <span>{error}</span>
            <button onClick={clearError} className="font-semibold underline">
              Dismiss
            </button>
          </div>
        )}

        {state && (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 px-3.5 py-2.5">
              <div className="text-[11px] uppercase text-slate-400">Remaining Purse</div>
              <div className="font-mono text-lg font-bold text-white">
                {formatINR(state.auction_summary.total_remaining_purse_lakhs)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 px-3.5 py-2.5">
              <div className="text-[11px] uppercase text-slate-400">Auction Spend</div>
              <div className="font-mono text-lg font-bold text-emerald-300">
                {formatINR(state.auction_summary.total_auction_spend_lakhs)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 px-3.5 py-2.5">
              <div className="text-[11px] uppercase text-slate-400">
                Players Sold / Unsold
              </div>
              <div className="font-mono text-lg font-bold text-slate-100">
                {state.auction_summary.sold_count}{" "}
                <span className="text-sm font-normal text-slate-400">
                  / {state.auction_summary.unsold_count}
                </span>
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 px-3.5 py-2.5">
              <div className="text-[11px] uppercase text-slate-400">Open Slots (OS)</div>
              <div className="font-mono text-lg font-bold text-amber-300">
                {state.scarcity.total_open_slots}{" "}
                <span className="text-sm font-normal text-slate-400">
                  ({state.scarcity.total_open_overseas_slots} OS)
                </span>
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 px-3.5 py-2.5">
              <div className="text-[11px] uppercase text-slate-400">Top Sale</div>
              <div className="truncate font-mono text-sm font-bold text-sky-300">
                {state.auction_summary.highest_sale
                  ? `${state.auction_summary.highest_sale.player_name} (${formatINR(
                      state.auction_summary.highest_sale.price_lakhs
                    )})`
                  : "None yet"}
              </div>
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
          <div className="space-y-4 xl:col-span-8">
            <LivePodiumHUD
              activeLot={state?.active_lot ?? null}
              valuation={state?.active_valuation ?? null}
              players={players}
              targetFranchise={franchise}
              onOpenNextLot={() => commands.openNextLot().catch(() => {})}
              onOpenSpecificLot={(id) =>
                commands.openSpecificLot(id).catch(() => {})
              }
            />

            <div className="flex flex-wrap items-center gap-2 border-b border-slate-800 pb-2">
              <button
                onClick={() => setTab("matrix")}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  tab === "matrix"
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
              >
                10-Franchise Gap Matrix
              </button>
              <button
                onClick={() => setTab("squad")}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  tab === "squad"
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
              >
                Existing &amp; Live Squad
              </button>
              <button
                onClick={() => setTab("scarcity")}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  tab === "scarcity"
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
              >
                Scarcity Radar &amp; 282-Player Pool
              </button>
              <button
                onClick={() => setTab("predictions")}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  tab === "predictions"
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-slate-200"
                }`}
              >
                Auction Predictions
              </button>
              <Link href="/" className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-sky-300 hover:text-sky-100">
                Back to Official War Room
              </Link>
            </div>

            {state && tab === "predictions" && (
              <AuctionPredictions players={players} franchises={state.franchises} />
            )}
            {state && tab === "matrix" && (
              <FranchiseMatrix
                franchises={state.franchises}
                selectedFranchise={franchise}
                onSelectFranchise={switchFranchise}
              />
            )}
            {state && tab === "squad" && (
              <SquadViewer franchise={selectedFranchiseObj} players={players} />
            )}
            {state && tab === "scarcity" && (
              <ScarcityRadar
                scarcity={state.scarcity}
                players={players}
                hasActiveLot={Boolean(state.active_lot)}
                onOpenSpecificLot={(id) =>
                  commands.openSpecificLot(id).catch(() => {})
                }
              />
            )}
          </div>

          <div className="xl:col-span-4">
            <OperatorConsole
              activeLot={state?.active_lot ?? null}
              franchises={state?.franchises ?? []}
              players={players}
              recentEvents={state?.recent_events ?? []}
              feedHealth={state?.feed_health ?? []}
              onOpenNext={() => commands.openNextLot().catch(() => {})}
              onBid={(code) => commands.placeBid(code).catch(() => {})}
              onSell={() => commands.sellActiveLot().catch(() => {})}
              onUnsold={() => commands.markUnsold().catch(() => {})}
              onVoid={(id) => commands.voidEvent(id).catch(() => {})}
            />
          </div>
        </div>
      </main>
    </div>
  );
}
