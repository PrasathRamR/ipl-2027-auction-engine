import type { AuctionEventDraft } from "@/types/auction";
import type { AuctionState } from "@/lib/engine/reducer";
import {
  computeFranchiseGapUrgency,
  computeScarcityRadar,
  marginalSquadGain,
  playerLiveFairValue,
  snapLakhs,
} from "@/lib/engine/analytics";
import { maxLegalBid, nextMinimumBid } from "@/lib/engine/rules";

/** Deterministic hash in [0.85, 1.15] per (player, franchise) so ceilings stay stable across serverless calls. */
function stableNoise(playerId: string, franchiseCode: string): number {
  const s = `${playerId}:${franchiseCode}`;
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  const unit = (Math.abs(h) % 1000) / 1000;
  return 0.85 + unit * 0.30;
}

export function computeNextReplayDraft(
  state: AuctionState,
  actorName?: string | null
): AuctionEventDraft | null {
  const simActor = actorName ? `Sim (${actorName})` : "Replay Sim";

  const totalOpen = Object.values(state.franchises).reduce(
    (s, f) => s + Math.max(0, state.config.max_squad_size - (f.indian_count + f.overseas_count)),
    0
  );
  if (totalOpen === 0 && !state.active_lot) return null;

  if (!state.active_lot) {
    const upcoming = Object.values(state.players)
      .filter((p) => p.auction_status === "UPCOMING" || p.auction_status === "RECALLED")
      .sort((a, b) => a.lot_number - b.lot_number);
    if (upcoming.length === 0) return null;
    const nxt = upcoming[0];
    return {
      event_type: "LOT_OPENED",
      source: "replay_simulator",
      actor_name: simActor,
      player_id: nxt.id,
      payload: { lot_number: nxt.lot_number, round_type: "REGULAR" },
    };
  }

  const lot = state.active_lot;
  const player = state.players[lot.player_id];
  const radar = computeScarcityRadar(state);
  const { fairValue } = playerLiveFairValue(player, radar);

  const nextBid = nextMinimumBid(
    lot.base_price_lakhs,
    lot.current_bid_lakhs,
    lot.bid_count,
    state.config
  );

  const willing: Array<{ code: string; ceiling: number }> = [];
  for (const f of Object.values(state.franchises)) {
    if (f.code === lot.leading_franchise) continue;
    const sq = f.indian_count + f.overseas_count;
    const legal = maxLegalBid(
      f.remaining_purse_lakhs,
      sq,
      f.overseas_count,
      player.is_overseas,
      state.config
    );
    if (legal < nextBid) continue;
    const urg = computeFranchiseGapUrgency(f, state.config);
    const gain = marginalSquadGain(f, player, state.config, urg);
    const noise = stableNoise(player.id, f.code);
    if (gain < 0.34 && noise < 1.03) continue;
    const ceiling = Math.min(
      legal,
      snapLakhs(fairValue * (0.62 + 0.68 * Math.min(1.35, gain)) * noise, 0)
    );
    if (ceiling >= nextBid) {
      willing.push({ code: f.code, ceiling });
    }
  }

  if (willing.length > 0) {
    willing.sort((a, b) => b.ceiling - a.ceiling);
    const pickIdx = willing.length > 1 && Math.random() < 0.35 ? 1 : 0;
    const bidder = willing[pickIdx].code;
    return {
      event_type: "BID_PLACED",
      source: "replay_simulator",
      actor_name: simActor,
      player_id: lot.player_id,
      franchise_code: bidder,
      payload: {
        lot_number: lot.lot_number,
        bid_amount_lakhs: nextBid,
        previous_bid_lakhs: lot.current_bid_lakhs,
        round_type: lot.round_type,
      },
    };
  }

  if (lot.bid_count > 0 && lot.leading_franchise) {
    return {
      event_type: "PLAYER_SOLD",
      source: "replay_simulator",
      actor_name: simActor,
      player_id: lot.player_id,
      franchise_code: lot.leading_franchise,
      payload: {
        lot_number: lot.lot_number,
        sold_price_lakhs: lot.current_bid_lakhs,
      },
    };
  }

  return {
    event_type: "PLAYER_UNSOLD",
    source: "replay_simulator",
    actor_name: simActor,
    player_id: lot.player_id,
    payload: { lot_number: lot.lot_number },
  };
}
