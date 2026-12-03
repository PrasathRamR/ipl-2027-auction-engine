"use client";

import React, { useState } from "react";
import { Pause, Play, RotateCcw, SkipForward } from "lucide-react";
import type { ReplayStatus } from "@/hooks/useAuctionStream";

interface Props {
  status: ReplayStatus;
  onStart: (speed: number) => void;
  onPause: () => void;
  onStep: () => void;
  onReset: () => void;
}

const SPEEDS = [1, 2, 5, 10, 20];

export function ReplayControls({
  status,
  onStart,
  onPause,
  onStep,
  onReset,
}: Props) {
  const [speed, setSpeed] = useState<number>(status.speed || 2);

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-800 bg-slate-900/90 px-3 py-1.5">
      <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
        Dry-Run Sim
      </span>
      {status.running ? (
        <button
          onClick={onPause}
          className="inline-flex items-center gap-1 rounded bg-amber-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-amber-500"
        >
          <Pause className="h-3.5 w-3.5" /> Pause
        </button>
      ) : (
        <button
          onClick={() => onStart(speed)}
          className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-500"
        >
          <Play className="h-3.5 w-3.5" /> Run
        </button>
      )}
      <button
        onClick={onStep}
        className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-xs text-slate-200 hover:bg-slate-700"
        title="Advance one auction event"
      >
        <SkipForward className="h-3.5 w-3.5" /> Step
      </button>
      <div className="flex items-center rounded border border-slate-800 bg-slate-950 p-0.5">
        {SPEEDS.map((s) => (
          <button
            key={s}
            onClick={() => {
              setSpeed(s);
              if (status.running) onStart(s);
            }}
            className={`rounded px-1.5 py-0.5 font-mono text-[11px] ${
              speed === s
                ? "bg-sky-600 font-bold text-white"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            {s}x
          </button>
        ))}
      </div>
      <button
        onClick={onReset}
        className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-300 hover:border-rose-500/60 hover:text-rose-300"
        title="Reset auction events to seq_id=0"
      >
        <RotateCcw className="h-3.5 w-3.5" /> Reset
      </button>
    </div>
  );
}
