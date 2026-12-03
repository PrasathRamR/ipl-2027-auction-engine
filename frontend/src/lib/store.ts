import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import type {
  AuctionEventDraft,
  AuctionEventRecord,
  FeedSource,
  OnlineUserView,
  WarRoomState,
} from "@/types/auction";
import { buildWarRoomState } from "@/lib/engine/analytics";
import { rebuildAuctionState, type AuctionState } from "@/lib/engine/reducer";
import { computeNextReplayDraft } from "@/lib/engine/replay";
import {
  resolvePriority,
  RuleViolationError,
  SOURCE_PRIORITY,
  validateEventAgainstState,
} from "@/lib/engine/rules";

const EVENTS_KEY = "ipl2027:events";
const SEQ_KEY = "ipl2027:seq";
const PRESENCE_KEY = "ipl2027:presence";
const PRESENCE_TTL_MS = 25_000;
const LOCAL_FILE = path.join("/tmp", "ipl2027-next-events.json");

interface PresenceEntry {
  client_id: string;
  user_name: string;
  war_room_franchise: string;
  connected_at: string;
  last_seen_ms: number;
}

interface LocalMemStore {
  events: AuctionEventRecord[];
  seq: number;
  presence: Map<string, PresenceEntry>;
  loadedFromDisk: boolean;
}

declare global {
  // eslint-disable-next-line no-var
  var __ipl2027LocalStore: LocalMemStore | undefined;
}

function getLocalStore(): LocalMemStore {
  if (!globalThis.__ipl2027LocalStore) {
    globalThis.__ipl2027LocalStore = {
      events: [],
      seq: 0,
      presence: new Map(),
      loadedFromDisk: false,
    };
  }
  const store = globalThis.__ipl2027LocalStore;
  if (!store.loadedFromDisk) {
    store.loadedFromDisk = true;
    try {
      if (fs.existsSync(LOCAL_FILE)) {
        const parsed = JSON.parse(fs.readFileSync(LOCAL_FILE, "utf-8"));
        if (Array.isArray(parsed.events)) {
          store.events = parsed.events;
          store.seq = Number(parsed.seq ?? parsed.events.length);
        }
      }
    } catch {
      // ignore corrupt local scratch file
    }
  }
  return store;
}

function persistLocalStore(store: LocalMemStore): void {
  try {
    fs.writeFileSync(
      LOCAL_FILE,
      JSON.stringify({ seq: store.seq, events: store.events }),
      "utf-8"
    );
  } catch {
    // ignore read-only fs environments
  }
}

function getUpstashConfig(): { url: string; token: string } | null {
  const url =
    process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL || "";
  const token =
    process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN || "";
  if (url && token) {
    return { url: url.replace(/\/+$/, ""), token };
  }
  return null;
}

export function getStorageMode(): "upstash_redis" | "local_fallback" {
  return getUpstashConfig() ? "upstash_redis" : "local_fallback";
}

async function upstashPipeline(commands: Array<Array<string | number>>): Promise<unknown[]> {
  const cfg = getUpstashConfig();
  if (!cfg) throw new Error("Upstash Redis is not configured");
  const res = await fetch(`${cfg.url}/pipeline`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${cfg.token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(commands),
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Upstash Redis error (${res.status}): ${await res.text()}`);
  }
  const data = (await res.json()) as Array<{ result?: unknown; error?: string }>;
  for (const item of data) {
    if (item.error) throw new Error(`Upstash command failed: ${item.error}`);
  }
  return data.map((d) => d.result);
}

export async function loadAllEvents(): Promise<AuctionEventRecord[]> {
  if (getUpstashConfig()) {
    const [rawList] = await upstashPipeline([["LRANGE", EVENTS_KEY, 0, -1]]);
    if (!Array.isArray(rawList)) return [];
    return rawList.map((item) =>
      typeof item === "string"
        ? (JSON.parse(item) as AuctionEventRecord)
        : (item as AuctionEventRecord)
    );
  }
  return [...getLocalStore().events];
}

export async function getCurrentSeq(): Promise<number> {
  if (getUpstashConfig()) {
    const [val] = await upstashPipeline([["GET", SEQ_KEY]]);
    return val ? Number(val) : 0;
  }
  return getLocalStore().seq;
}

export async function upsertPresence(
  clientId: string,
  userName: string,
  warRoomFranchise: string
): Promise<OnlineUserView[]> {
  const nowMs = Date.now();
  const cleanName = (userName || "Guest").trim().slice(0, 40) || "Guest";
  const cleanFranchise = (warRoomFranchise || "RCB").toUpperCase();
  const entry: PresenceEntry = {
    client_id: clientId,
    user_name: cleanName,
    war_room_franchise: cleanFranchise,
    connected_at: new Date(nowMs).toISOString(),
    last_seen_ms: nowMs,
  };

  if (getUpstashConfig()) {
    const [, rawMap] = await upstashPipeline([
      ["HSET", PRESENCE_KEY, clientId, JSON.stringify(entry)],
      ["HGETALL", PRESENCE_KEY],
    ]);
    return parsePresenceAndPrune(rawMap, nowMs, true);
  }

  const store = getLocalStore();
  const existing = store.presence.get(clientId);
  if (existing) entry.connected_at = existing.connected_at;
  store.presence.set(clientId, entry);
  for (const [k, v] of store.presence.entries()) {
    if (nowMs - v.last_seen_ms > PRESENCE_TTL_MS) {
      store.presence.delete(k);
    }
  }
  return Array.from(store.presence.values()).map((p) => ({
    client_id: p.client_id,
    user_name: p.user_name,
    war_room_franchise: p.war_room_franchise,
    connected_at: p.connected_at,
    actions_count: 0,
  }));
}

export async function listOnlineUsers(): Promise<OnlineUserView[]> {
  const nowMs = Date.now();
  if (getUpstashConfig()) {
    const [rawMap] = await upstashPipeline([["HGETALL", PRESENCE_KEY]]);
    return parsePresenceAndPrune(rawMap, nowMs, false);
  }
  const store = getLocalStore();
  for (const [k, v] of store.presence.entries()) {
    if (nowMs - v.last_seen_ms > PRESENCE_TTL_MS) {
      store.presence.delete(k);
    }
  }
  return Array.from(store.presence.values()).map((p) => ({
    client_id: p.client_id,
    user_name: p.user_name,
    war_room_franchise: p.war_room_franchise,
    connected_at: p.connected_at,
    actions_count: 0,
  }));
}

function parsePresenceAndPrune(
  rawMap: unknown,
  nowMs: number,
  pruneStale: boolean
): OnlineUserView[] {
  const entries: PresenceEntry[] = [];
  const staleIds: string[] = [];

  // Upstash HGETALL returns flat array [k1, v1, k2, v2, ...]
  if (Array.isArray(rawMap)) {
    for (let i = 0; i + 1 < rawMap.length; i += 2) {
      const k = String(rawMap[i]);
      const v = rawMap[i + 1];
      try {
        const parsed = (typeof v === "string" ? JSON.parse(v) : v) as PresenceEntry;
        if (nowMs - parsed.last_seen_ms <= PRESENCE_TTL_MS) {
          entries.push(parsed);
        } else {
          staleIds.push(k);
        }
      } catch {
        staleIds.push(k);
      }
    }
  } else if (rawMap && typeof rawMap === "object") {
    for (const [k, v] of Object.entries(rawMap as Record<string, unknown>)) {
      try {
        const parsed = (typeof v === "string" ? JSON.parse(v) : v) as PresenceEntry;
        if (nowMs - parsed.last_seen_ms <= PRESENCE_TTL_MS) {
          entries.push(parsed);
        } else {
          staleIds.push(k);
        }
      } catch {
        staleIds.push(k);
      }
    }
  }

  if (pruneStale && staleIds.length > 0 && getUpstashConfig()) {
    void upstashPipeline([["HDEL", PRESENCE_KEY, ...staleIds]]).catch(() => {});
  }

  return entries.map((p) => ({
    client_id: p.client_id,
    user_name: p.user_name,
    war_room_franchise: p.war_room_franchise,
    connected_at: p.connected_at,
    actions_count: 0,
  }));
}

function semanticKey(
  etype: string,
  playerId: string | null | undefined,
  franchiseCode: string | null | undefined,
  payload: Record<string, unknown> | undefined
): string | null {
  if (etype === "BID_PLACED" && playerId) {
    return `BID:${playerId}:${franchiseCode ?? ""}:${Number(payload?.bid_amount_lakhs ?? 0)}`;
  }
  if (etype === "PLAYER_SOLD" && playerId) {
    return `SOLD:${playerId}:${franchiseCode ?? ""}:${Number(payload?.sold_price_lakhs ?? 0)}`;
  }
  if (etype === "LOT_OPENED" && playerId) {
    return `OPEN:${playerId}:${String(payload?.round_type ?? "REGULAR")}`;
  }
  return null;
}

export async function ingestEvent(
  draft: AuctionEventDraft
): Promise<{ record: AuctionEventRecord | null; status: string; state: AuctionState }> {
  const events = await loadAllEvents();
  const state = rebuildAuctionState(events);

  const source: FeedSource = draft.source ?? "operator_console";
  const priority = resolvePriority(draft);
  const eventId = draft.event_id || randomUUID();

  // 1. Exact UUID idempotency check
  const existingById = events.find((e) => e.event_id === eventId);
  if (existingById) {
    return { record: existingById, status: "DUPLICATE_EVENT_ID", state };
  }

  // 2. Semantic deduplication & source-priority gate
  const semKey = semanticKey(
    draft.event_type,
    draft.player_id,
    draft.franchise_code?.toUpperCase(),
    draft.payload
  );
  if (semKey) {
    const voided = new Set(
      events
        .filter((e) => e.event_type === "EVENT_VOIDED" && e.supersedes_event_id)
        .map((e) => e.supersedes_event_id as string)
    );
    let prevPrio = -1;
    for (const ev of events) {
      if (ev.is_voided || voided.has(ev.event_id)) continue;
      if (
        semanticKey(ev.event_type, ev.player_id, ev.franchise_code, ev.payload) === semKey
      ) {
        prevPrio = Math.max(prevPrio, ev.source_priority);
      }
    }
    if (prevPrio >= 0 && priority <= prevPrio) {
      return { record: null, status: "DEDUPLICATED_BY_PRIORITY", state };
    }
  }

  if (
    draft.event_type === "BID_PLACED" &&
    state.active_lot &&
    draft.player_id === state.active_lot.player_id &&
    priority < SOURCE_PRIORITY.operator_console
  ) {
    const amt = Number(draft.payload?.bid_amount_lakhs ?? 0);
    if (amt <= state.active_lot.current_bid_lakhs) {
      return { record: null, status: "STALE_LOWER_PRIORITY_BID", state };
    }
  }

  // 3. Validate IPL 2027 rules
  if (draft.event_type === "EVENT_VOIDED" || draft.event_type === "EVENT_CORRECTED") {
    if (!draft.supersedes_event_id) {
      throw new RuleViolationError(`${draft.event_type} requires supersedes_event_id`);
    }
    const exists = events.some((e) => e.event_id === draft.supersedes_event_id);
    if (!exists) {
      throw new RuleViolationError(
        `supersedes_event_id ${draft.supersedes_event_id} not found`
      );
    }
  } else {
    validateEventAgainstState(draft, state);
  }

  const nowIso = new Date().toISOString();
  const payload: Record<string, unknown> = { ...(draft.payload ?? {}) };
  let franchiseCode = draft.franchise_code ? draft.franchise_code.toUpperCase() : null;
  if (draft.event_type === "PLAYER_SOLD" && state.active_lot) {
    franchiseCode = franchiseCode || state.active_lot.leading_franchise;
    if (payload.sold_price_lakhs === undefined) {
      payload.sold_price_lakhs = state.active_lot.current_bid_lakhs;
    }
  }

  const actorName = (draft.actor_name ?? "").trim().slice(0, 40) || "Guest";

  // 4. Persist atomically with monotonic seq_id
  let seqId: number;
  if (getUpstashConfig()) {
    const [nextSeq] = await upstashPipeline([["INCR", SEQ_KEY]]);
    seqId = Number(nextSeq);
  } else {
    const local = getLocalStore();
    local.seq += 1;
    seqId = local.seq;
  }

  const record: AuctionEventRecord = {
    seq_id: seqId,
    event_id: eventId,
    event_type: draft.event_type,
    source,
    source_priority: priority,
    actor_name: actorName,
    occurred_at: draft.occurred_at || nowIso,
    ingested_at: nowIso,
    player_id: draft.player_id ?? null,
    franchise_code: franchiseCode,
    supersedes_event_id: draft.supersedes_event_id ?? null,
    is_voided: false,
    payload,
  };

  if (getUpstashConfig()) {
    await upstashPipeline([["RPUSH", EVENTS_KEY, JSON.stringify(record)]]);
  } else {
    const local = getLocalStore();
    local.events.push(record);
    persistLocalStore(local);
  }

  const allUpdated = [...events, record];
  const nextState = rebuildAuctionState(allUpdated);
  const isResync =
    record.event_type === "EVENT_VOIDED" || record.event_type === "EVENT_CORRECTED";

  return {
    record,
    status: isResync ? "RESYNCED" : "APPLIED",
    state: nextState,
  };
}

export async function resetAuctionStore(): Promise<void> {
  if (getUpstashConfig()) {
    await upstashPipeline([
      ["DEL", EVENTS_KEY],
      ["SET", SEQ_KEY, 0],
    ]);
    return;
  }
  const local = getLocalStore();
  local.events = [];
  local.seq = 0;
  persistLocalStore(local);
}

export async function getWarRoomSnapshot(
  targetFranchise: string
): Promise<WarRoomState> {
  const [events, onlineUsers] = await Promise.all([
    loadAllEvents(),
    listOnlineUsers(),
  ]);
  const state = rebuildAuctionState(events);
  return buildWarRoomState(
    state,
    events,
    targetFranchise,
    onlineUsers,
    getStorageMode()
  );
}

export async function stepReplayOnce(
  actorName?: string | null
): Promise<{ record: AuctionEventRecord | null; seq_id: number }> {
  const events = await loadAllEvents();
  const state = rebuildAuctionState(events);
  const draft = computeNextReplayDraft(state, actorName);
  if (!draft) {
    return { record: null, seq_id: state.last_seq_id };
  }
  const res = await ingestEvent(draft);
  return { record: res.record, seq_id: res.state.last_seq_id };
}
