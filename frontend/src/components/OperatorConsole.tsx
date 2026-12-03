"use client";

import React, { useEffect, useState } from "react";
import { Activity, Gavel, Keyboard, RotateCcw, XCircle } from "lucide-react";
import type {
  ActiveLotView,
  AuctionEventRecord,
  FeedHealthItem,
  FranchiseStateView,
  PlayerView,
} from "@/types/auction";
import { formatINR } from "@/lib/format";

const FRANCHISE_ORDER = [
  "CSK",
  "MI",
  "RCB",
  "KKR",
  "SRH",
  "RR",
  "DC",
  "PBKS",
  "GT",
  "LSG",
];

interface Props {
  activeLot: ActiveLotView | null;
  franchises: FranchiseStateView[];
  players: PlayerView[];
  recentEvents: AuctionEventRecord[];
  feedHealth: FeedHealthItem[];
  onOpenNext: () => void;
  onBid: (code: string) => void;
  onSell: () => void;
  onUnsold: () => void;
  onVoid: (eventId: string) => void;
}

export function OperatorConsole({
  activeLot,
  franchises,
  players,
  recentEvents,
  feedHealth,
  onOpenNext,
  onBid,
  onSell,
  onUnsold,
  onVoid,
}: Props) {
  const [userFilter, setUserFilter] = useState<string>("ALL");
  const latestNonVoidEvent = [...recentEvents]
    .reverse()
    .find(
      (e) =>
        !e.is_voided &&
        e.event_type !== "EVENT_VOIDED" &&
        e.event_type !== "EVENT_CORRECTED"
    );

  // Keyboard-first war-room shortcuts
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT")
      ) {
        return;
      }

      const key = e.key.toLowerCase();
      if (key === "n" && !activeLot) {
        e.preventDefault();
        onOpenNext();
      } else if (key === "s" && activeLot && activeLot.bid_count > 0) {
        e.preventDefault();
        onSell();
      } else if (key === "u" && activeLot && activeLot.bid_count === 0) {
        e.preventDefault();
        onUnsold();
      } else if (key === "z" && latestNonVoidEvent) {
        e.preventDefault();
        onVoid(latestNonVoidEvent.event_id);
      } else if (activeLot && /^[0-9]$/.test(key)) {
        const idx = key === "0" ? 9 : parseInt(key, 10) - 1;
        const fcode = FRANCHISE_ORDER[idx];
        if (fcode && fcode !== activeLot.leading_franchise) {
          e.preventDefault();
          onBid(fcode);
        }
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [activeLot, latestNonVoidEvent, onBid, onOpenNext, onSell, onUnsold, onVoid]);

  const fMap = Object.fromEntries(franchises.map((f) => [f.code, f]));

  return (
    <div className="space-y-4">
      {/* Fast-Entry Paddles */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <Keyboard className="h-4 w-4 text-emerald-400" />
            Operator Fast-Entry Console
          </h3>
          <span className="font-mono text-[11px] text-slate-400">
            Keys: 1-0 Bid · N Next · S Sold · U Unsold · Z Undo
          </span>
        </div>

        {/* 10 Franchise Bid Paddles */}
        <div className="grid grid-cols-5 gap-2">
          {FRANCHISE_ORDER.map((code, idx) => {
            const f = fMap[code];
            const isLeading = activeLot?.leading_franchise === code;
            const nextBid = activeLot?.next_min_bid_lakhs ?? 0;
            const legalCap = activeLot?.is_overseas
              ? f?.max_legal_bid_overseas_lakhs ?? 0
              : f?.max_legal_bid_indian_lakhs ?? 0;
            const disabled = !activeLot || isLeading || legalCap < nextBid;
            const shortcut = idx === 9 ? "0" : String(idx + 1);

            return (
              <button
                key={code}
                disabled={disabled}
                onClick={() => onBid(code)}
                className={`relative rounded-lg border px-2 py-2 text-left transition ${
                  isLeading
                    ? "border-emerald-500 bg-emerald-500/20 text-emerald-200"
                    : disabled
                    ? "cursor-not-allowed border-slate-800 bg-slate-950/40 text-slate-600"
                    : "border-slate-700 bg-slate-950 text-slate-100 hover:border-emerald-400 hover:bg-slate-800"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold">{code}</span>
                  <kbd className="rounded bg-slate-800 px-1 font-mono text-[10px] text-slate-400">
                    {shortcut}
                  </kbd>
                </div>
                <div className="mt-0.5 font-mono text-[10px] text-slate-400">
                  {f ? formatINR(f.remaining_purse_lakhs) : "—"}
                </div>
              </button>
            );
          })}
        </div>

        {/* Hammer Controls */}
        <div className="mt-3 grid grid-cols-4 gap-2">
          <button
            disabled={Boolean(activeLot)}
            onClick={onOpenNext}
            className="rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-2 text-xs font-semibold text-sky-200 transition hover:bg-sky-500/25 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Next Lot (N)
          </button>
          <button
            disabled={!activeLot || activeLot.bid_count === 0}
            onClick={onSell}
            className="flex items-center justify-center gap-1 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Gavel className="h-3.5 w-3.5" /> SOLD (S)
          </button>
          <button
            disabled={!activeLot || activeLot.bid_count > 0}
            onClick={onUnsold}
            className="flex items-center justify-center gap-1 rounded-lg border border-amber-500/40 bg-amber-500/15 px-3 py-2 text-xs font-semibold text-amber-200 transition hover:bg-amber-500/25 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <XCircle className="h-3.5 w-3.5" /> Unsold (U)
          </button>
          <button
            disabled={!latestNonVoidEvent}
            onClick={() => latestNonVoidEvent && onVoid(latestNonVoidEvent.event_id)}
            className="flex items-center justify-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/15 px-3 py-2 text-xs font-semibold text-rose-200 transition hover:bg-rose-500/25 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Undo (Z)
          </button>
        </div>
      </div>

      {/* Feed Health & Attributed Multiplayer Change Log */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="mb-2.5 flex items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <Activity className="h-4 w-4 text-sky-400" />
            Multiplayer Change Log
          </h3>
          <select
            value={userFilter}
            onChange={(e) => setUserFilter(e.target.value)}
            className="rounded border border-slate-700 bg-slate-950 px-2 py-0.5 text-[11px] text-slate-200"
          >
            <option value="ALL">All Users</option>
            {Array.from(
              new Set(recentEvents.map((e) => e.actor_name).filter(Boolean) as string[])
            ).map((actor) => (
              <option key={actor} value={actor}>
                {actor}
              </option>
            ))}
          </select>
        </div>
        <div className="mb-3 space-y-1.5">
          {feedHealth.map((fh) => (
            <div
              key={fh.source}
              className="flex items-center justify-between rounded-lg bg-slate-950/60 px-2.5 py-1.5 text-xs"
            >
              <div className="flex items-center gap-2">
                <span
                  className={`h-2 w-2 rounded-full ${
                    fh.status === "LIVE"
                      ? "bg-emerald-400"
                      : fh.status === "DEGRADED"
                      ? "bg-rose-400"
                      : "bg-slate-500"
                  }`}
                />
                <span className="text-slate-200">{fh.adapter_name}</span>
              </div>
              <span className="font-mono text-[11px] text-slate-400">
                P{fh.priority} · {fh.events_ingested} ev
              </span>
            </div>
          ))}
        </div>

        <div className="max-h-64 space-y-1.5 overflow-y-auto font-mono text-[11px]">
          {(() => {
            const pMap = Object.fromEntries(players.map((p) => [p.id, p.full_name]));
            return [...recentEvents]
              .reverse()
              .filter((ev) => userFilter === "ALL" || ev.actor_name === userFilter)
              .slice(0, 25)
              .map((ev) => (
                <div
                  key={ev.seq_id}
                  className={`rounded border border-slate-800/70 px-2.5 py-1.5 ${
                    ev.is_voided
                      ? "bg-rose-950/30 text-slate-500 line-through"
                      : "bg-slate-950/60 text-slate-200"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-semibold">
                      #{ev.seq_id} {ev.event_type}{" "}
                      {ev.franchise_code ? `[${ev.franchise_code}]` : ""}
                    </span>
                    <span className="shrink-0 font-bold text-emerald-300">
                      {typeof ev.payload?.bid_amount_lakhs === "number"
                        ? formatINR(ev.payload.bid_amount_lakhs)
                        : typeof ev.payload?.sold_price_lakhs === "number"
                        ? formatINR(ev.payload.sold_price_lakhs)
                        : ""}
                    </span>
                  </div>
                  <div className="mt-0.5 flex items-center justify-between gap-2 text-[10px]">
                    <span className="truncate text-slate-400">
                      {ev.player_id && pMap[ev.player_id] ? pMap[ev.player_id] : "—"}
                    </span>
                    <span className="shrink-0 rounded bg-emerald-500/15 px-1.5 py-0.5 font-sans font-semibold text-emerald-300">
                      by {ev.actor_name || ev.source}
                    </span>
                  </div>
                </div>
              ));
          })()}
        </div>
      </div>
    </div>
  );
}
