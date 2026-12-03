"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { OnlineUserView, PlayerView, WarRoomState } from "@/types/auction";
import { formatINR } from "@/lib/format";

// Same-origin Next.js API routes by default (works natively on Vercel with zero config)
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export interface ReplayStatus {
  running: boolean;
  speed: number;
  seq_id: number;
}

export interface TeammateToast {
  id: string;
  actor: string;
  text: string;
}

function getOrCreateClientId(): string {
  if (typeof window === "undefined") return "ssr";
  const key = "ipl2027_tab_client_id";
  let cid = sessionStorage.getItem(key);
  if (!cid) {
    cid = Math.random().toString(36).slice(2, 10);
    sessionStorage.setItem(key, cid);
  }
  return cid;
}

export function useAuctionStream(initialFranchise: string = "RCB") {
  const [franchise, setFranchiseState] = useState<string>(initialFranchise);
  const [userName, setUserNameState] = useState<string>("");
  const [nameReady, setNameReady] = useState<boolean>(false);
  const [state, setState] = useState<WarRoomState | null>(null);
  const [players, setPlayers] = useState<PlayerView[]>([]);
  const [connected, setConnected] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [toasts, setToasts] = useState<TeammateToast[]>([]);
  const [replayStatus, setReplayStatus] = useState<ReplayStatus>({
    running: false,
    speed: 2,
    seq_id: 0,
  });

  const lastSeqRef = useRef<number>(-1);
  const franchiseRef = useRef<string>(initialFranchise);
  const userNameRef = useRef<string>("");
  const playersRef = useRef<PlayerView[]>([]);
  const clientIdRef = useRef<string>("ssr");
  const replayTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const replayRunningRef = useRef<boolean>(false);
  const replaySpeedRef = useRef<number>(2);

  useEffect(() => {
    clientIdRef.current = getOrCreateClientId();
    const saved =
      typeof window !== "undefined"
        ? localStorage.getItem("ipl2027_user_name") || ""
        : "";
    if (saved) {
      userNameRef.current = saved;
      setUserNameState(saved);
    }
    setNameReady(true);
  }, []);

  const pushToast = useCallback((actor: string, text: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev.slice(-4), { id, actor, text }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3500);
  }, []);

  const fetchPlayers = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/players?limit=300`, {
        cache: "no-store",
      });
      if (res.ok) {
        const list = (await res.json()) as PlayerView[];
        playersRef.current = list;
        setPlayers(list);
      }
    } catch {
      // ignore transient network errors
    }
  }, []);

  const syncState = useCallback(
    async (forceFull = false) => {
      try {
        const qs = new URLSearchParams({ franchise: franchiseRef.current });
        if (!forceFull && lastSeqRef.current >= 0) {
          qs.set("since_seq", String(lastSeqRef.current));
        }
        const res = await fetch(`${API_BASE}/api/state?${qs.toString()}`, {
          cache: "no-store",
        });
        if (!res.ok) throw new Error(`Sync failed (${res.status})`);
        const data = await res.json();
        setConnected(true);
        setError(null);

        if (data.unchanged) {
          setState((prev) =>
            prev
              ? {
                  ...prev,
                  online_users: (data.online_users || prev.online_users) as OnlineUserView[],
                }
              : prev
          );
          return;
        }

        const nextState = data as WarRoomState;
        const prevSeq = lastSeqRef.current;
        lastSeqRef.current = nextState.seq_id;
        setState(nextState);
        setReplayStatus((prev) => ({ ...prev, seq_id: nextState.seq_id }));

        if (prevSeq >= 0 && nextState.seq_id > prevSeq) {
          fetchPlayers();
          // Notify if a teammate made the latest change
          const latest = nextState.recent_events[nextState.recent_events.length - 1];
          const myName = userNameRef.current || "Guest";
          if (
            latest &&
            latest.actor_name &&
            latest.actor_name !== myName &&
            !latest.actor_name.startsWith("Sim")
          ) {
            const pMap = Object.fromEntries(
              playersRef.current.map((p) => [p.id, p.full_name])
            );
            const pname =
              latest.player_id && pMap[latest.player_id]
                ? ` (${pMap[latest.player_id]})`
                : "";
            const amt =
              typeof latest.payload?.bid_amount_lakhs === "number"
                ? ` ${formatINR(latest.payload.bid_amount_lakhs)}`
                : typeof latest.payload?.sold_price_lakhs === "number"
                ? ` ${formatINR(latest.payload.sold_price_lakhs)}`
                : "";
            pushToast(
              latest.actor_name,
              `${latest.event_type}${
                latest.franchise_code ? ` [${latest.franchise_code}]` : ""
              }${amt}${pname}`
            );
          }
        }
      } catch (e) {
        setConnected(false);
        setError(e instanceof Error ? e.message : "Failed to sync auction state");
      }
    },
    [fetchPlayers, pushToast]
  );

  const sendPresenceHeartbeat = useCallback(async () => {
    if (!userNameRef.current) return;
    try {
      const res = await fetch(`${API_BASE}/api/presence`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Name": userNameRef.current,
        },
        body: JSON.stringify({
          client_id: clientIdRef.current,
          user_name: userNameRef.current,
          war_room_franchise: franchiseRef.current,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.online_users)) {
          setState((prev) =>
            prev
              ? { ...prev, online_users: data.online_users as OnlineUserView[] }
              : prev
          );
        }
      }
    } catch {
      // ignore transient heartbeat failure
    }
  }, []);

  // Live sequence polling (1.2s) + presence heartbeat (5s)
  useEffect(() => {
    if (!nameReady) return;
    fetchPlayers();
    syncState(true);
    if (userNameRef.current) {
      sendPresenceHeartbeat();
    }

    const pollId = setInterval(() => {
      syncState(false);
    }, 1200);
    const hbId = setInterval(() => {
      sendPresenceHeartbeat();
    }, 5000);

    return () => {
      clearInterval(pollId);
      clearInterval(hbId);
    };
  }, [nameReady, userName, fetchPlayers, syncState, sendPresenceHeartbeat]);

  const setUserName = useCallback(
    (raw: string) => {
      const cleaned = raw.trim().slice(0, 40);
      if (!cleaned) return;
      userNameRef.current = cleaned;
      setUserNameState(cleaned);
      if (typeof window !== "undefined") {
        localStorage.setItem("ipl2027_user_name", cleaned);
      }
      sendPresenceHeartbeat();
    },
    [sendPresenceHeartbeat]
  );

  const switchFranchise = useCallback(
    (code: string) => {
      const upper = code.toUpperCase();
      franchiseRef.current = upper;
      setFranchiseState(upper);
      syncState(true);
      sendPresenceHeartbeat();
    },
    [syncState, sendPresenceHeartbeat]
  );

  const postCommand = useCallback(
    async (path: string, body?: Record<string, unknown>) => {
      setError(null);
      const actor = userNameRef.current || "Guest";
      const res = await fetch(`${API_BASE}${path}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-Name": actor,
        },
        body: body ? JSON.stringify({ ...body, actor_name: actor }) : undefined,
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({ detail: res.statusText }));
        const msg = errData.detail || "Command rejected";
        setError(msg);
        throw new Error(msg);
      }
      const result = await res.json();
      await syncState(true);
      await fetchPlayers();
      return result;
    },
    [syncState, fetchPlayers]
  );

  const stopClientReplay = useCallback(() => {
    replayRunningRef.current = false;
    if (replayTimerRef.current) {
      clearTimeout(replayTimerRef.current);
      replayTimerRef.current = null;
    }
    setReplayStatus((prev) => ({ ...prev, running: false }));
  }, []);

  const scheduleNextReplayTick = useCallback(() => {
    if (!replayRunningRef.current) return;
    const delayMs = Math.max(180, Math.round(1400 / replaySpeedRef.current));
    replayTimerRef.current = setTimeout(async () => {
      if (!replayRunningRef.current) return;
      try {
        const res = await postCommand("/api/replay/step", {});
        if (res.done) {
          stopClientReplay();
          return;
        }
      } catch {
        stopClientReplay();
        return;
      }
      scheduleNextReplayTick();
    }, delayMs);
  }, [postCommand, stopClientReplay]);

  useEffect(() => {
    return () => {
      if (replayTimerRef.current) clearTimeout(replayTimerRef.current);
    };
  }, []);

  const commands = {
    openNextLot: () => postCommand("/api/operator/lot/open", {}),
    openSpecificLot: (playerId: string) =>
      postCommand("/api/operator/lot/open", { player_id: playerId }),
    placeBid: (franchiseCode: string, bidAmountLakhs?: number) =>
      postCommand("/api/operator/bid", {
        franchise_code: franchiseCode,
        ...(bidAmountLakhs ? { bid_amount_lakhs: bidAmountLakhs } : {}),
      }),
    sellActiveLot: () => postCommand("/api/operator/lot/sell", {}),
    markUnsold: () => postCommand("/api/operator/lot/unsold", {}),
    voidEvent: (eventId: string, reason = "Operator undo") =>
      postCommand(`/api/operator/events/${eventId}/void`, { reason }),
    startReplay: async (speed: number) => {
      replaySpeedRef.current = speed;
      setReplayStatus((prev) => ({ ...prev, running: true, speed }));
      if (!replayRunningRef.current) {
        replayRunningRef.current = true;
        scheduleNextReplayTick();
      }
    },
    pauseReplay: async () => {
      stopClientReplay();
    },
    stepReplay: async () => {
      await postCommand("/api/replay/step", {});
    },
    resetReplay: async () => {
      stopClientReplay();
      lastSeqRef.current = -1;
      await postCommand("/api/replay/reset", {});
    },
  };

  return {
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
    clearError: () => setError(null),
    replayStatus,
    commands,
  };
}
