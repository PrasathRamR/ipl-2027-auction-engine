from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from uuid import UUID

from app.config import AuctionConfigData
from app.domain.enums import AuctionStatus, EventType
from app.domain.rules import (
    ActiveLotRuleSnapshot,
    FranchiseRuleSnapshot,
    PlayerRuleSnapshot,
    max_legal_bid,
    next_minimum_bid,
    validate_event,
)
from app.domain.schemas import (
    ActiveLotView,
    AuctionEventDraft,
    AuctionEventRecord,
    FranchiseStateView,
    PlayerMetricsView,
    PlayerView,
    RetainedPlayerView,
)


@dataclass
class FranchiseMutableState:
    code: str
    name: str
    primary_color: str
    home_venue: str
    retained_spend_lakhs: int
    remaining_purse_lakhs: int
    indian_count: int
    overseas_count: int
    venue_profile_weights: dict[str, float]
    archetype_coverage: dict[str, float]
    retained_players: list[RetainedPlayerView] = field(default_factory=list)
    acquired_player_ids: list[UUID] = field(default_factory=list)

    @property
    def squad_count(self) -> int:
        return self.indian_count + self.overseas_count

    def to_view(self, config: AuctionConfigData) -> FranchiseStateView:
        return FranchiseStateView(
            code=self.code,
            name=self.name,
            primary_color=self.primary_color,
            home_venue=self.home_venue,
            retained_spend_lakhs=self.retained_spend_lakhs,
            remaining_purse_lakhs=self.remaining_purse_lakhs,
            squad_count=self.squad_count,
            indian_count=self.indian_count,
            overseas_count=self.overseas_count,
            open_slots=max(0, config.max_squad_size - self.squad_count),
            open_overseas_slots=max(0, config.max_overseas - self.overseas_count),
            max_legal_bid_indian_lakhs=max_legal_bid(
                self.remaining_purse_lakhs,
                self.squad_count,
                self.overseas_count,
                False,
                config,
            ),
            max_legal_bid_overseas_lakhs=max_legal_bid(
                self.remaining_purse_lakhs,
                self.squad_count,
                self.overseas_count,
                True,
                config,
            ),
            venue_profile_weights=dict(self.venue_profile_weights),
            archetype_coverage={k: round(v, 3) for k, v in self.archetype_coverage.items()},
            retained_players=list(self.retained_players),
            acquired_player_ids=list(self.acquired_player_ids),
        )


@dataclass
class PlayerMutableState:
    id: UUID
    lot_number: int
    set_number: int
    set_code: str
    set_category: str
    full_name: str
    nationality: str
    is_overseas: bool
    is_capped: bool
    primary_role: str
    tactical_archetypes: dict[str, float]
    base_price_lakhs: int
    metrics: PlayerMetricsView
    auction_status: AuctionStatus = AuctionStatus.UPCOMING
    sold_to_franchise: str | None = None
    sold_price_lakhs: int | None = None

    def to_view(self) -> PlayerView:
        return PlayerView(
            id=self.id,
            lot_number=self.lot_number,
            set_number=self.set_number,
            set_code=self.set_code,
            set_category=self.set_category,
            full_name=self.full_name,
            nationality=self.nationality,
            is_overseas=self.is_overseas,
            is_capped=self.is_capped,
            primary_role=self.primary_role,
            tactical_archetypes=dict(self.tactical_archetypes),
            base_price_lakhs=self.base_price_lakhs,
            auction_status=self.auction_status,
            sold_to_franchise=self.sold_to_franchise,
            sold_price_lakhs=self.sold_price_lakhs,
            metrics=self.metrics,
        )


@dataclass
class ActiveLotMutableState:
    player_id: UUID
    lot_number: int
    player_name: str
    primary_role: str
    is_overseas: bool
    base_price_lakhs: int
    current_bid_lakhs: int
    leading_franchise: str | None = None
    bid_count: int = 0
    round_type: str = "REGULAR"
    recent_bids: list[dict] = field(default_factory=list)

    def to_view(self, config: AuctionConfigData) -> ActiveLotView:
        return ActiveLotView(
            player_id=self.player_id,
            lot_number=self.lot_number,
            player_name=self.player_name,
            primary_role=self.primary_role,
            is_overseas=self.is_overseas,
            base_price_lakhs=self.base_price_lakhs,
            current_bid_lakhs=self.current_bid_lakhs,
            leading_franchise=self.leading_franchise,
            next_min_bid_lakhs=next_minimum_bid(
                self.base_price_lakhs,
                self.current_bid_lakhs,
                self.bid_count,
                config,
            ),
            bid_count=self.bid_count,
            round_type=self.round_type,
            recent_bids=list(self.recent_bids[-12:]),
        )


@dataclass
class AuctionState:
    """In-memory projection derived deterministically from base seed + auction_events."""

    config: AuctionConfigData
    franchises: dict[str, FranchiseMutableState]
    players: dict[str, PlayerMutableState]
    active_lot: ActiveLotMutableState | None = None
    last_seq_id: int = 0

    def rule_snapshots(
        self,
    ) -> tuple[
        dict[str, FranchiseRuleSnapshot],
        dict[str, PlayerRuleSnapshot],
        ActiveLotRuleSnapshot | None,
    ]:
        f_snaps = {
            code: FranchiseRuleSnapshot(
                code=f.code,
                remaining_purse_lakhs=f.remaining_purse_lakhs,
                squad_count=f.squad_count,
                overseas_count=f.overseas_count,
            )
            for code, f in self.franchises.items()
        }
        p_snaps = {
            pid: PlayerRuleSnapshot(
                id_str=pid,
                is_overseas=p.is_overseas,
                base_price_lakhs=p.base_price_lakhs,
                status=p.auction_status,
            )
            for pid, p in self.players.items()
        }
        lot_snap = (
            ActiveLotRuleSnapshot(
                player_id_str=str(self.active_lot.player_id),
                current_bid_lakhs=self.active_lot.current_bid_lakhs,
                leading_franchise=self.active_lot.leading_franchise,
                bid_count=self.active_lot.bid_count,
            )
            if self.active_lot
            else None
        )
        return f_snaps, p_snaps, lot_snap

    def validate_draft(self, draft: AuctionEventDraft) -> None:
        f_snaps, p_snaps, lot_snap = self.rule_snapshots()
        validate_event(draft, f_snaps, p_snaps, lot_snap, self.config)

    def apply_record(self, event: AuctionEventRecord) -> None:
        """Apply a single non-voided canonical event record to mutate projection."""
        self.last_seq_id = max(self.last_seq_id, event.seq_id)
        if event.is_voided:
            return

        etype = event.event_type
        if etype in {EventType.EVENT_VOIDED, EventType.EVENT_CORRECTED}:
            return

        if etype == EventType.LOT_RECALLED_ACCELERATED:
            assert event.player_id is not None
            player = self.players[str(event.player_id)]
            player.auction_status = AuctionStatus.RECALLED
            return

        if etype == EventType.LOT_OPENED:
            assert event.player_id is not None
            player = self.players[str(event.player_id)]
            round_type = str(event.payload.get("round_type", "REGULAR"))
            if player.auction_status == AuctionStatus.RECALLED:
                round_type = "ACCELERATED"
            player.auction_status = AuctionStatus.ON_HAMMER
            self.active_lot = ActiveLotMutableState(
                player_id=player.id,
                lot_number=player.lot_number,
                player_name=player.full_name,
                primary_role=player.primary_role,
                is_overseas=player.is_overseas,
                base_price_lakhs=player.base_price_lakhs,
                current_bid_lakhs=0,
                leading_franchise=None,
                bid_count=0,
                round_type=round_type,
                recent_bids=[],
            )
            return

        if etype == EventType.BID_PLACED:
            assert self.active_lot is not None and event.franchise_code is not None
            amount = int(event.payload["bid_amount_lakhs"])
            self.active_lot.current_bid_lakhs = amount
            self.active_lot.leading_franchise = event.franchise_code
            self.active_lot.bid_count += 1
            self.active_lot.recent_bids.append(
                {
                    "seq_id": event.seq_id,
                    "event_id": str(event.event_id),
                    "franchise_code": event.franchise_code,
                    "bid_amount_lakhs": amount,
                    "source": event.source.value,
                    "actor_name": event.actor_name,
                    "occurred_at": event.occurred_at.isoformat(),
                }
            )
            return

        if etype == EventType.PLAYER_SOLD:
            assert self.active_lot is not None and event.player_id is not None
            player = self.players[str(event.player_id)]
            winner_code = event.franchise_code or self.active_lot.leading_franchise
            assert winner_code is not None
            sold_price = int(
                event.payload.get("sold_price_lakhs", self.active_lot.current_bid_lakhs)
            )
            franchise = self.franchises[winner_code]

            franchise.remaining_purse_lakhs -= sold_price
            if player.is_overseas:
                franchise.overseas_count += 1
            else:
                franchise.indian_count += 1
            franchise.acquired_player_ids.append(player.id)

            # Update franchise tactical archetype coverage based on acquired player quality
            for arch, weight in player.tactical_archetypes.items():
                quality_scale = 0.65 + 0.35 * (player.metrics.vorp_overall / 10.0)
                franchise.archetype_coverage[arch] = (
                    franchise.archetype_coverage.get(arch, 0.0) + weight * quality_scale
                )

            player.auction_status = AuctionStatus.SOLD
            player.sold_to_franchise = winner_code
            player.sold_price_lakhs = sold_price
            self.active_lot = None
            return

        if etype == EventType.PLAYER_UNSOLD:
            assert event.player_id is not None
            player = self.players[str(event.player_id)]
            player.auction_status = AuctionStatus.UNSOLD
            self.active_lot = None
            return


def rebuild_state_from_events(
    initial_state: AuctionState,
    events: list[AuctionEventRecord],
) -> AuctionState:
    """Deterministically reconstruct exact auction state from base seed + event log.

    Handles `EVENT_VOIDED` and `EVENT_CORRECTED` cleanly by resolving superseded
    events before replaying the ordered stream.
    """
    state = deepcopy(initial_state)
    ordered = sorted(events, key=lambda e: e.seq_id)

    voided_ids: set[UUID] = set()
    replacements: dict[UUID, AuctionEventRecord] = {}

    for ev in ordered:
        if ev.is_voided:
            voided_ids.add(ev.event_id)
        if ev.event_type == EventType.EVENT_VOIDED and ev.supersedes_event_id:
            voided_ids.add(ev.supersedes_event_id)
        elif ev.event_type == EventType.EVENT_CORRECTED and ev.supersedes_event_id:
            voided_ids.add(ev.supersedes_event_id)
            corrected_payload = dict(ev.payload)
            corrected_type = EventType(
                corrected_payload.pop("corrected_event_type", EventType.BID_PLACED.value)
            )
            replacements[ev.supersedes_event_id] = AuctionEventRecord(
                seq_id=ev.seq_id,
                event_id=ev.event_id,
                event_type=corrected_type,
                source=ev.source,
                source_priority=ev.source_priority,
                actor_name=ev.actor_name,
                occurred_at=ev.occurred_at,
                ingested_at=ev.ingested_at,
                player_id=ev.player_id,
                franchise_code=ev.franchise_code,
                supersedes_event_id=ev.supersedes_event_id,
                is_voided=False,
                payload=corrected_payload,
            )

    for ev in ordered:
        state.last_seq_id = max(state.last_seq_id, ev.seq_id)
        if ev.event_type in {EventType.EVENT_VOIDED, EventType.EVENT_CORRECTED}:
            continue
        if ev.event_id in replacements:
            state.apply_record(replacements[ev.event_id])
            continue
        if ev.event_id in voided_ids:
            continue
        state.apply_record(ev)

    return state
