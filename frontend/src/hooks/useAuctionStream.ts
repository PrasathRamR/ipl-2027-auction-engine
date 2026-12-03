"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { OnlineUserView, PlayerView, WarRoomState } from "@/types/auction";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export interface ReplayStatus {
  running: boolean;
  speed: number;
  seq_id: number;
}

export function useAuctionStream(initialFranchise: string = "RCB") {
  const [franchise, setFranchiseState] = useState<string>(initialFranchise);
  const [userName, setUserNameState] = useState<string>("");
  const [nameReady, setNameReady] = useState<boolean>(false);
  const [state, setState] = useState<WarRoomState | null>(null);
  const [players, setPlayers] = useState<PlayerView[]>([]);
  const [connected, setConnected] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [replayStatus, setReplayStatus] = useState<ReplayStatus>({
    running: false,
    speed: 2,
    seq_id: 0,
  });

  const wsRef = useRef<WebSocket | null>(null);
  const lastSeqRef = useRef<number>(0);
  const franchiseRef = useRef<string>(initialFranchise);
  const userNameRef = useRef<string>("");

  useEffect(() => {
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

  const fetchPlayers = useCallback(async () => {
    try {
      const res = await fetch(`${API_URL}/api/players?limit=300`);
      if (res.ok) {
        setPlayers((await res.json()) as PlayerView[]);
      }
    } catch {
      // ignore transient errors
    }
  }, []);

  const fetchReplayStatus = useCallback(async () => {
    try {
      const res = await fetch(`${API_URL}/api/replay/status`);
      if (res.ok) {
        setReplayStatus((await res.json()) as ReplayStatus);
      }
    } catch {
      // ignore
    }
  }, []);

  const fetchInitialSnapshot = useCallback(async (fcode: string) => {
    try {
      const res = await fetch(
        `${API_URL}/api/state?franchise=${encodeURIComponent(fcode)}`
      );
      if (res.ok) {
        const snap = (await res.json()) as WarRoomState;
        lastSeqRef.current = snap.seq_id;
        setState(snap);
        setError(null);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to reach backend API");
    }
  }, []);

  useEffect(() => {
    if (!nameReady) return;
    let active = true;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (!active) return;
      const uname = encodeURIComponent(userNameRef.current || "Guest");
      const url = `${WS_URL}/ws/auction?franchise=${encodeURIComponent(
        franchiseRef.current
      )}&since_seq=${lastSeqRef.current}&user_name=${uname}`;
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (!active) return;
        setConnected(true);
        setError(null);
      };

      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (msg.type === "presence_update") {
            setState((prev) =>
              prev
                ? {
                    ...prev,
                    online_users: (msg.online_users || []) as OnlineUserView[],
                    user_contributions: (msg.user_contributions || {}) as Record<
                      string,
                      number
                    >,
                  }
                : prev
            );
            return;
          }
          if (msg.state) {
            const nextState = msg.state as WarRoomState;
            lastSeqRef.current = nextState.seq_id;
            setState(nextState);
            const etype = msg.event?.event_type;
            if (
              msg.type === "initial_sync" ||
              msg.type === "state_resync" ||
              etype === "PLAYER_SOLD" ||
              etype === "PLAYER_UNSOLD" ||
              etype === "LOT_OPENED"
            ) {
              fetchPlayers();
            }
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onerror = () => {
        if (!active) return;
        setConnected(false);
      };

      ws.onclose = () => {
        if (!active) return;
        setConnected(false);
        reconnectTimer = setTimeout(connect, 1500);
      };
    };

    fetchInitialSnapshot(franchiseRef.current);
    fetchPlayers();
    fetchReplayStatus();
    if (userNameRef.current) {
      connect();
    }

    return () => {
      active = false;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      wsRef.current?.close();
    };
  }, [nameReady, userName, fetchInitialSnapshot, fetchPlayers, fetchReplayStatus]);

  const setUserName = useCallback((raw: string) => {
    const cleaned = raw.trim().slice(0, 40);
    if (!cleaned) return;
    userNameRef.current = cleaned;
    setUserNameState(cleaned);
    if (typeof window !== "undefined") {
      localStorage.setItem("ipl2027_user_name", cleaned);
    }
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({ action: "set_user_name", user_name: cleaned })
      );
    }
  }, []);

  const switchFranchise = useCallback(
    (code: string) => {
      const upper = code.toUpperCase();
      franchiseRef.current = upper;
      setFranchiseState(upper);
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(
          JSON.stringify({ action: "switch_franchise", franchise_code: upper })
        );
      } else {
        fetchInitialSnapshot(upper);
      }
    },
    [fetchInitialSnapshot]
  );

  const postCommand = useCallback(
    async (path: string, body?: Record<string, unknown>) => {
      setError(null);
      const actor = userNameRef.current || "Guest";
      const res = await fetch(`${API_URL}${path}`, {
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
      return res.json();
    },
    []
  );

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
    markUnsold: () => postCommand("/api/operator/lot/unsold"),
    voidEvent: (eventId: string, reason = "Operator undo") =>
      postCommand(`/api/operator/events/${eventId}/void`, { reason }),
    startReplay: async (speed: number) => {
      const st = await postCommand("/api/replay/start", { speed });
      setReplayStatus(st);
    },
    pauseReplay: async () => {
      const st = await postCommand("/api/replay/pause");
      setReplayStatus(st);
    },
    stepReplay: async () => {
      const res = await postCommand("/api/replay/step");
      if (res.status) setReplayStatus(res.status);
    },
    resetReplay: async () => {
      await postCommand("/api/replay/reset");
      setReplayStatus({ running: false, speed: replayStatus.speed, seq_id: 0 });
      fetchPlayers();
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
    clearError: () => setError(null),
    replayStatus,
    commands,
  };
}
