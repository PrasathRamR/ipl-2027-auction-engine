import configRaw from "@/data/ipl_2027_config.json";
import franchisesRaw from "@/data/franchises_2027.json";
import playersRaw from "@/data/players_2027.json";
import retainedRaw from "@/data/retained_squads_2027.json";
import type {
  ActiveLotView,
  AuctionConfigData,
  AuctionEventRecord,
  EventType,
  FranchiseStateView,
  PlayerView,
  RecentBidItem,
  RetainedPlayerView,
} from "@/types/auction";
import { maxLegalBid, nextMinimumBid } from "@/lib/engine/rules";

export interface FranchiseMutableState {
  code: string;
  name: string;
  primary_color: string;
  home_venue: string;
  retained_spend_lakhs: number;
  remaining_purse_lakhs: number;
  indian_count: number;
  overseas_count: number;
  venue_profile_weights: Record<string, number>;
  archetype_coverage: Record<string, number>;
  retained_players: RetainedPlayerView[];
  acquired_player_ids: string[];
}

export interface ActiveLotMutableState {
  player_id: string;
  lot_number: number;
  player_name: string;
  primary_role: string;
  is_overseas: boolean;
  base_price_lakhs: number;
  current_bid_lakhs: number;
  leading_franchise: string | null;
  bid_count: number;
  round_type: string;
  recent_bids: RecentBidItem[];
}

export interface AuctionState {
  config: AuctionConfigData;
  franchises: Record<string, FranchiseMutableState>;
  players: Record<string, PlayerView>;
  active_lot: ActiveLotMutableState | null;
  last_seq_id: number;
}

const CONFIG: AuctionConfigData = configRaw as unknown as AuctionConfigData;
const RETAINED_BY_TEAM = retainedRaw as unknown as Record<string, RetainedPlayerView[]>;
const PLAYERS_SEED = playersRaw as unknown as Array<
  Omit<PlayerView, "auction_status" | "sold_to_franchise" | "sold_price_lakhs">
>;

export function createInitialAuctionState(): AuctionState {
  const franchises: Record<string, FranchiseMutableState> = {};
  for (const f of franchisesRaw) {
    franchises[f.code] = {
      code: f.code,
      name: f.name,
      primary_color: f.primary_color,
      home_venue: f.home_venue,
      retained_spend_lakhs: f.retained_spend_lakhs,
      remaining_purse_lakhs: f.remaining_purse_lakhs,
      indian_count: f.retained_indian_count,
      overseas_count: f.retained_overseas_count,
      venue_profile_weights: { ...f.venue_profile_weights },
      archetype_coverage: { ...f.retained_archetype_coverage },
      retained_players: (RETAINED_BY_TEAM[f.code] || []).map((rp) => ({
        ...rp,
        tactical_archetypes: { ...rp.tactical_archetypes },
      })),
      acquired_player_ids: [],
    };
  }

  const players: Record<string, PlayerView> = {};
  for (const p of PLAYERS_SEED) {
    players[p.id] = {
      ...p,
      tactical_archetypes: { ...p.tactical_archetypes },
      metrics: { ...p.metrics },
      auction_status: "UPCOMING",
      sold_to_franchise: null,
      sold_price_lakhs: null,
    };
  }

  return {
    config: CONFIG,
    franchises,
    players,
    active_lot: null,
    last_seq_id: 0,
  };
}

export function franchiseToView(
  f: FranchiseMutableState,
  config: AuctionConfigData,
  gapUrgency: Record<string, number> = {}
): FranchiseStateView {
  const squadCount = f.indian_count + f.overseas_count;
  const roundedCov: Record<string, number> = {};
  for (const [k, v] of Object.entries(f.archetype_coverage)) {
    roundedCov[k] = Math.round(v * 1000) / 1000;
  }
  return {
    code: f.code,
    name: f.name,
    primary_color: f.primary_color,
    home_venue: f.home_venue,
    retained_spend_lakhs: f.retained_spend_lakhs,
    remaining_purse_lakhs: f.remaining_purse_lakhs,
    squad_count: squadCount,
    indian_count: f.indian_count,
    overseas_count: f.overseas_count,
    open_slots: Math.max(0, config.max_squad_size - squadCount),
    open_overseas_slots: Math.max(0, config.max_overseas - f.overseas_count),
    max_legal_bid_indian_lakhs: maxLegalBid(
      f.remaining_purse_lakhs,
      squadCount,
      f.overseas_count,
      false,
      config
    ),
    max_legal_bid_overseas_lakhs: maxLegalBid(
      f.remaining_purse_lakhs,
      squadCount,
      f.overseas_count,
      true,
      config
    ),
    venue_profile_weights: { ...f.venue_profile_weights },
    archetype_coverage: roundedCov,
    archetype_gap_urgency: gapUrgency,
    retained_players: f.retained_players,
    acquired_player_ids: [...f.acquired_player_ids],
  };
}

export function activeLotToView(
  lot: ActiveLotMutableState,
  config: AuctionConfigData
): ActiveLotView {
  return {
    player_id: lot.player_id,
    lot_number: lot.lot_number,
    player_name: lot.player_name,
    primary_role: lot.primary_role,
    is_overseas: lot.is_overseas,
    base_price_lakhs: lot.base_price_lakhs,
    current_bid_lakhs: lot.current_bid_lakhs,
    leading_franchise: lot.leading_franchise,
    next_min_bid_lakhs: nextMinimumBid(
      lot.base_price_lakhs,
      lot.current_bid_lakhs,
      lot.bid_count,
      config
    ),
    bid_count: lot.bid_count,
    round_type: lot.round_type,
    recent_bids: lot.recent_bids.slice(-12),
  };
}

export function applyEventToState(
  state: AuctionState,
  event: AuctionEventRecord
): void {
  state.last_seq_id = Math.max(state.last_seq_id, event.seq_id);
  if (event.is_voided) return;

  const etype = event.event_type;
  if (etype === "EVENT_VOIDED" || etype === "EVENT_CORRECTED") return;

  if (etype === "LOT_RECALLED_ACCELERATED" && event.player_id) {
    const p = state.players[event.player_id];
    if (p) p.auction_status = "RECALLED";
    return;
  }

  if (etype === "LOT_OPENED" && event.player_id) {
    const p = state.players[event.player_id];
    if (!p) return;
    let roundType = String(event.payload?.round_type ?? "REGULAR");
    if (p.auction_status === "RECALLED") roundType = "ACCELERATED";
    p.auction_status = "ON_HAMMER";
    state.active_lot = {
      player_id: p.id,
      lot_number: p.lot_number,
      player_name: p.full_name,
      primary_role: p.primary_role,
      is_overseas: p.is_overseas,
      base_price_lakhs: p.base_price_lakhs,
      current_bid_lakhs: 0,
      leading_franchise: null,
      bid_count: 0,
      round_type: roundType,
      recent_bids: [],
    };
    return;
  }

  if (etype === "BID_PLACED" && state.active_lot && event.franchise_code) {
    const amount = Number(event.payload?.bid_amount_lakhs ?? 0);
    state.active_lot.current_bid_lakhs = amount;
    state.active_lot.leading_franchise = event.franchise_code;
    state.active_lot.bid_count += 1;
    state.active_lot.recent_bids.push({
      seq_id: event.seq_id,
      event_id: event.event_id,
      franchise_code: event.franchise_code,
      bid_amount_lakhs: amount,
      source: event.source,
      actor_name: event.actor_name,
      occurred_at: event.occurred_at,
    });
    return;
  }

  if (etype === "PLAYER_SOLD" && state.active_lot && event.player_id) {
    const p = state.players[event.player_id];
    const winnerCode = event.franchise_code || state.active_lot.leading_franchise;
    if (!p || !winnerCode) return;
    const f = state.franchises[winnerCode];
    if (!f) return;

    const soldPrice = Number(
      event.payload?.sold_price_lakhs ?? state.active_lot.current_bid_lakhs
    );
    f.remaining_purse_lakhs -= soldPrice;
    if (p.is_overseas) f.overseas_count += 1;
    else f.indian_count += 1;
    f.acquired_player_ids.push(p.id);

    const qScale = 0.65 + 0.35 * (p.metrics.vorp_overall / 10.0);
    for (const [arch, w] of Object.entries(p.tactical_archetypes)) {
      f.archetype_coverage[arch] = (f.archetype_coverage[arch] ?? 0) + w * qScale;
    }

    p.auction_status = "SOLD";
    p.sold_to_franchise = winnerCode;
    p.sold_price_lakhs = soldPrice;
    state.active_lot = null;
    return;
  }

  if (etype === "PLAYER_UNSOLD" && event.player_id) {
    const p = state.players[event.player_id];
    if (p) p.auction_status = "UNSOLD";
    state.active_lot = null;
  }
}

export function rebuildAuctionState(events: AuctionEventRecord[]): AuctionState {
  const state = createInitialAuctionState();
  const ordered = [...events].sort((a, b) => a.seq_id - b.seq_id);

  const voidedIds = new Set<string>();
  const replacements = new Map<string, AuctionEventRecord>();

  for (const ev of ordered) {
    if (ev.is_voided) voidedIds.add(ev.event_id);
    if (ev.event_type === "EVENT_VOIDED" && ev.supersedes_event_id) {
      voidedIds.add(ev.supersedes_event_id);
    } else if (ev.event_type === "EVENT_CORRECTED" && ev.supersedes_event_id) {
      voidedIds.add(ev.supersedes_event_id);
      const nextPayload = { ...(ev.payload || {}) };
      const correctedType = String(
        nextPayload.corrected_event_type ?? "BID_PLACED"
      ) as EventType;
      delete nextPayload.corrected_event_type;
      replacements.set(ev.supersedes_event_id, {
        ...ev,
        event_type: correctedType,
        is_voided: false,
        payload: nextPayload,
      });
    }
  }

  for (const ev of ordered) {
    state.last_seq_id = Math.max(state.last_seq_id, ev.seq_id);
    if (ev.event_type === "EVENT_VOIDED" || ev.event_type === "EVENT_CORRECTED") {
      continue;
    }
    const rep = replacements.get(ev.event_id);
    if (rep) {
      applyEventToState(state, rep);
      continue;
    }
    if (voidedIds.has(ev.event_id)) continue;
    applyEventToState(state, ev);
  }

  return state;
}
