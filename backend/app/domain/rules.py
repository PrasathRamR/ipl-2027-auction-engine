from __future__ import annotations

from dataclasses import dataclass

from app.config import AuctionConfigData
from app.domain.enums import AuctionStatus, EventType
from app.domain.schemas import AuctionEventDraft


class RuleViolationError(ValueError):
    """Raised when an incoming auction event violates IPL 2027 auction rules."""


@dataclass(frozen=True)
class FranchiseRuleSnapshot:
    code: str
    remaining_purse_lakhs: int
    squad_count: int
    overseas_count: int


@dataclass(frozen=True)
class PlayerRuleSnapshot:
    id_str: str
    is_overseas: bool
    base_price_lakhs: int
    status: AuctionStatus


@dataclass(frozen=True)
class ActiveLotRuleSnapshot:
    player_id_str: str
    current_bid_lakhs: int
    leading_franchise: str | None
    bid_count: int


def next_bid_increment(current_bid_lakhs: int, config: AuctionConfigData) -> int:
    """Return the IPL increment slab (in Lakhs) for the current bid level."""
    for slab in config.bid_increment_slabs:
        if current_bid_lakhs < slab.up_to_lakhs:
            return slab.increment_lakhs
    return config.bid_increment_slabs[-1].increment_lakhs


def next_minimum_bid(
    base_price_lakhs: int,
    current_bid_lakhs: int,
    bid_count: int,
    config: AuctionConfigData,
) -> int:
    """Compute the minimum legal next bid on an open lot."""
    if bid_count == 0:
        return base_price_lakhs
    return current_bid_lakhs + next_bid_increment(current_bid_lakhs, config)


def max_legal_bid(
    remaining_purse_lakhs: int,
    squad_count: int,
    overseas_count: int,
    is_overseas: bool,
    config: AuctionConfigData,
) -> int:
    """Compute the strict legal maximum bid (in Lakhs) for a franchise.

    Enforces:
    - Squad size cap (<= 25)
    - Overseas player cap (<= 8)
    - Mandatory purse reserve so the franchise can always reach min_squad_size (18)
      at min_base_price_lakhs (30L).
    """
    if squad_count >= config.max_squad_size:
        return 0
    if is_overseas and overseas_count >= config.max_overseas:
        return 0
    remaining_min_slots_after_this = max(0, config.min_squad_size - squad_count - 1)
    mandatory_reserve = remaining_min_slots_after_this * config.min_base_price_lakhs
    return max(0, remaining_purse_lakhs - mandatory_reserve)


def validate_event(
    draft: AuctionEventDraft,
    franchises: dict[str, FranchiseRuleSnapshot],
    players: dict[str, PlayerRuleSnapshot],
    active_lot: ActiveLotRuleSnapshot | None,
    config: AuctionConfigData,
) -> None:
    """Validate an event draft against current auction state and IPL 2027 rules."""
    etype = draft.event_type

    if etype in {EventType.EVENT_VOIDED, EventType.EVENT_CORRECTED}:
        if not draft.supersedes_event_id:
            raise RuleViolationError(f"{etype.value} requires supersedes_event_id")
        return

    if etype == EventType.LOT_RECALLED_ACCELERATED:
        if not draft.player_id:
            raise RuleViolationError("LOT_RECALLED_ACCELERATED requires player_id")
        pid = str(draft.player_id)
        player = players.get(pid)
        if not player:
            raise RuleViolationError(f"Unknown player_id {pid}")
        if player.status not in {AuctionStatus.UNSOLD, AuctionStatus.UPCOMING}:
            raise RuleViolationError(
                f"Cannot recall player in status {player.status.value}"
            )
        return

    if etype == EventType.LOT_OPENED:
        if active_lot is not None:
            raise RuleViolationError(
                f"Another lot ({active_lot.player_id_str}) is currently on the hammer"
            )
        if not draft.player_id:
            raise RuleViolationError("LOT_OPENED requires player_id")
        pid = str(draft.player_id)
        player = players.get(pid)
        if not player:
            raise RuleViolationError(f"Unknown player_id {pid}")
        if player.status not in {AuctionStatus.UPCOMING, AuctionStatus.RECALLED, AuctionStatus.UNSOLD}:
            raise RuleViolationError(
                f"Player {pid} cannot be opened from status {player.status.value}"
            )
        return

    if etype == EventType.BID_PLACED:
        if active_lot is None:
            raise RuleViolationError("No active lot on the hammer for BID_PLACED")
        if not draft.player_id or str(draft.player_id) != active_lot.player_id_str:
            raise RuleViolationError("BID_PLACED player_id does not match active lot")
        if not draft.franchise_code or draft.franchise_code not in franchises:
            raise RuleViolationError(f"Unknown franchise_code: {draft.franchise_code}")

        bid_amount = int(draft.payload.get("bid_amount_lakhs", 0))
        player = players[active_lot.player_id_str]
        franchise = franchises[draft.franchise_code]

        if active_lot.leading_franchise == draft.franchise_code:
            raise RuleViolationError(
                f"{draft.franchise_code} already holds the leading bid"
            )

        min_req = next_minimum_bid(
            player.base_price_lakhs,
            active_lot.current_bid_lakhs,
            active_lot.bid_count,
            config,
        )
        if bid_amount < min_req:
            raise RuleViolationError(
                f"Bid {bid_amount}L is below minimum legal bid {min_req}L"
            )
        if active_lot.bid_count > 0:
            step = next_bid_increment(active_lot.current_bid_lakhs, config)
            # Allow standard slab multiples or exact jump bids (above min_req)
            if (bid_amount - active_lot.current_bid_lakhs) < step:
                raise RuleViolationError(
                    f"Bid increment must be at least {step}L"
                )

        legal_cap = max_legal_bid(
            franchise.remaining_purse_lakhs,
            franchise.squad_count,
            franchise.overseas_count,
            player.is_overseas,
            config,
        )
        if bid_amount > legal_cap:
            raise RuleViolationError(
                f"{draft.franchise_code} bid {bid_amount}L exceeds Max Legal Bid {legal_cap}L"
            )
        return

    if etype == EventType.PLAYER_SOLD:
        if active_lot is None:
            raise RuleViolationError("No active lot to sell")
        if not draft.player_id or str(draft.player_id) != active_lot.player_id_str:
            raise RuleViolationError("PLAYER_SOLD player_id does not match active lot")
        winner = draft.franchise_code or active_lot.leading_franchise
        if not winner or winner not in franchises:
            raise RuleViolationError("PLAYER_SOLD requires a valid winning franchise")
        sold_price = int(draft.payload.get("sold_price_lakhs", active_lot.current_bid_lakhs))
        player = players[active_lot.player_id_str]
        franchise = franchises[winner]
        if sold_price < player.base_price_lakhs:
            raise RuleViolationError(
                f"Sold price {sold_price}L cannot be below base price {player.base_price_lakhs}L"
            )
        legal_cap = max_legal_bid(
            franchise.remaining_purse_lakhs,
            franchise.squad_count,
            franchise.overseas_count,
            player.is_overseas,
            config,
        )
        if sold_price > legal_cap:
            raise RuleViolationError(
                f"Sold price {sold_price}L exceeds {winner} Max Legal Bid {legal_cap}L"
            )
        return

    if etype == EventType.PLAYER_UNSOLD:
        if active_lot is None:
            raise RuleViolationError("No active lot to mark unsold")
        if not draft.player_id or str(draft.player_id) != active_lot.player_id_str:
            raise RuleViolationError("PLAYER_UNSOLD player_id does not match active lot")
        if active_lot.bid_count > 0:
            raise RuleViolationError(
                "Cannot mark a lot UNSOLD once valid bids have been placed (void bids first)"
            )
        return
