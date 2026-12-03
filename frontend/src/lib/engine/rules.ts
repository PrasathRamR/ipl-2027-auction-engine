import type {
  AuctionConfigData,
  AuctionEventDraft,
  FeedSource,
} from "@/types/auction";
import type { AuctionState } from "@/lib/engine/reducer";

export class RuleViolationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "RuleViolationError";
  }
}

export const SOURCE_PRIORITY: Record<FeedSource, number> = {
  operator_console: 100,
  replay_simulator: 80,
  external_api: 60,
  external_webhook: 50,
};

export function resolvePriority(draft: AuctionEventDraft): number {
  if (typeof draft.source_priority === "number") return draft.source_priority;
  const src: FeedSource = draft.source ?? "operator_console";
  return SOURCE_PRIORITY[src] ?? 50;
}

export function nextBidIncrement(
  currentBidLakhs: number,
  config: AuctionConfigData
): number {
  for (const slab of config.bid_increment_slabs) {
    if (currentBidLakhs < slab.up_to_lakhs) {
      return slab.increment_lakhs;
    }
  }
  return config.bid_increment_slabs[config.bid_increment_slabs.length - 1]
    .increment_lakhs;
}

export function nextMinimumBid(
  basePriceLakhs: number,
  currentBidLakhs: number,
  bidCount: number,
  config: AuctionConfigData
): number {
  if (bidCount === 0) return basePriceLakhs;
  return currentBidLakhs + nextBidIncrement(currentBidLakhs, config);
}

export function maxLegalBid(
  remainingPurseLakhs: number,
  squadCount: number,
  overseasCount: number,
  isOverseas: boolean,
  config: AuctionConfigData
): number {
  if (squadCount >= config.max_squad_size) return 0;
  if (isOverseas && overseasCount >= config.max_overseas) return 0;
  const remainingMinAfterThis = Math.max(0, config.min_squad_size - squadCount - 1);
  const reserve = remainingMinAfterThis * config.min_base_price_lakhs;
  return Math.max(0, remainingPurseLakhs - reserve);
}

export function validateEventAgainstState(
  draft: AuctionEventDraft,
  state: AuctionState
): void {
  const { config, franchises, players, active_lot: activeLot } = state;
  const etype = draft.event_type;

  if (etype === "EVENT_VOIDED" || etype === "EVENT_CORRECTED") {
    if (!draft.supersedes_event_id) {
      throw new RuleViolationError(`${etype} requires supersedes_event_id`);
    }
    return;
  }

  if (etype === "LOT_RECALLED_ACCELERATED") {
    if (!draft.player_id) {
      throw new RuleViolationError("LOT_RECALLED_ACCELERATED requires player_id");
    }
    const p = players[draft.player_id];
    if (!p) throw new RuleViolationError(`Unknown player_id ${draft.player_id}`);
    if (p.auction_status !== "UNSOLD" && p.auction_status !== "UPCOMING") {
      throw new RuleViolationError(`Cannot recall player in status ${p.auction_status}`);
    }
    return;
  }

  if (etype === "LOT_OPENED") {
    if (activeLot !== null) {
      throw new RuleViolationError(
        `Lot #${activeLot.lot_number} (${activeLot.player_name}) is currently on the hammer`
      );
    }
    if (!draft.player_id) throw new RuleViolationError("LOT_OPENED requires player_id");
    const p = players[draft.player_id];
    if (!p) throw new RuleViolationError(`Unknown player_id ${draft.player_id}`);
    if (
      p.auction_status !== "UPCOMING" &&
      p.auction_status !== "RECALLED" &&
      p.auction_status !== "UNSOLD"
    ) {
      throw new RuleViolationError(`Player cannot be opened from status ${p.auction_status}`);
    }
    return;
  }

  if (etype === "BID_PLACED") {
    if (!activeLot) {
      throw new RuleViolationError("No active lot on the hammer for BID_PLACED");
    }
    if (!draft.player_id || draft.player_id !== activeLot.player_id) {
      throw new RuleViolationError("BID_PLACED player_id does not match active lot");
    }
    const fcode = draft.franchise_code?.toUpperCase();
    if (!fcode || !franchises[fcode]) {
      throw new RuleViolationError(`Unknown franchise_code: ${draft.franchise_code}`);
    }
    if (activeLot.leading_franchise === fcode) {
      throw new RuleViolationError(`${fcode} already holds the leading bid`);
    }

    const player = players[activeLot.player_id];
    const franchise = franchises[fcode];
    const bidAmount = Number(draft.payload?.bid_amount_lakhs ?? 0);
    const minReq = nextMinimumBid(
      player.base_price_lakhs,
      activeLot.current_bid_lakhs,
      activeLot.bid_count,
      config
    );
    if (bidAmount < minReq) {
      throw new RuleViolationError(`Bid ${bidAmount}L is below minimum legal bid ${minReq}L`);
    }
    if (activeLot.bid_count > 0) {
      const step = nextBidIncrement(activeLot.current_bid_lakhs, config);
      if (bidAmount - activeLot.current_bid_lakhs < step) {
        throw new RuleViolationError(`Bid increment must be at least ${step}L`);
      }
    }

    const legalCap = maxLegalBid(
      franchise.remaining_purse_lakhs,
      franchise.indian_count + franchise.overseas_count,
      franchise.overseas_count,
      player.is_overseas,
      config
    );
    if (bidAmount > legalCap) {
      throw new RuleViolationError(
        `${fcode} bid ${bidAmount}L exceeds Max Legal Bid ${legalCap}L`
      );
    }
    return;
  }

  if (etype === "PLAYER_SOLD") {
    if (!activeLot) throw new RuleViolationError("No active lot to sell");
    if (!draft.player_id || draft.player_id !== activeLot.player_id) {
      throw new RuleViolationError("PLAYER_SOLD player_id does not match active lot");
    }
    const winner = (draft.franchise_code || activeLot.leading_franchise || "").toUpperCase();
    if (!winner || !franchises[winner]) {
      throw new RuleViolationError("PLAYER_SOLD requires a valid winning franchise");
    }
    const soldPrice = Number(draft.payload?.sold_price_lakhs ?? activeLot.current_bid_lakhs);
    const player = players[activeLot.player_id];
    const franchise = franchises[winner];
    if (soldPrice < player.base_price_lakhs) {
      throw new RuleViolationError(
        `Sold price ${soldPrice}L cannot be below base price ${player.base_price_lakhs}L`
      );
    }
    const legalCap = maxLegalBid(
      franchise.remaining_purse_lakhs,
      franchise.indian_count + franchise.overseas_count,
      franchise.overseas_count,
      player.is_overseas,
      config
    );
    if (soldPrice > legalCap) {
      throw new RuleViolationError(
        `Sold price ${soldPrice}L exceeds ${winner} Max Legal Bid ${legalCap}L`
      );
    }
    return;
  }

  if (etype === "PLAYER_UNSOLD") {
    if (!activeLot) throw new RuleViolationError("No active lot to mark unsold");
    if (!draft.player_id || draft.player_id !== activeLot.player_id) {
      throw new RuleViolationError("PLAYER_UNSOLD player_id does not match active lot");
    }
    if (activeLot.bid_count > 0) {
      throw new RuleViolationError(
        "Cannot mark a lot UNSOLD once valid bids have been placed (undo bids first)"
      );
    }
  }
}
