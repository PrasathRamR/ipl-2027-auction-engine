from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.analytics.engine import WarRoomAnalyticsEngine
from app.db.models import (
    AuctionEventModel,
    FranchiseModel,
    PlayerModel,
    SquadRosterModel,
    ValuationSnapshotModel,
)
from app.db.session import DatabaseManager
from app.domain.enums import (
    SOURCE_PRIORITY,
    AuctionStatus,
    EventType,
    FeedHealthStatus,
    FeedSource,
)
from app.domain.reducer import AuctionState, rebuild_state_from_events
from app.domain.rules import RuleViolationError
from app.domain.schemas import (
    AuctionEventDraft,
    AuctionEventRecord,
    FeedHealthItem,
    WarRoomStateResponse,
)
from app.ingestion.seeder import load_initial_auction_state, seed_database
from app.streaming.event_bus import EventBus
from app.streaming.ws_hub import WebSocketHub

logger = logging.getLogger(__name__)


def _row_to_record(row: AuctionEventModel) -> AuctionEventRecord:
    occ = row.occurred_at
    ing = row.ingested_at
    if occ.tzinfo is None:
        occ = occ.replace(tzinfo=timezone.utc)
    if ing.tzinfo is None:
        ing = ing.replace(tzinfo=timezone.utc)
    return AuctionEventRecord(
        seq_id=row.seq_id,
        event_id=UUID(row.event_id),
        event_type=EventType(row.event_type),
        source=FeedSource(row.source),
        source_priority=row.source_priority,
        actor_name=row.actor_name,
        occurred_at=occ,
        ingested_at=ing,
        player_id=UUID(row.player_id) if row.player_id else None,
        franchise_code=row.franchise_code,
        supersedes_event_id=UUID(row.supersedes_event_id) if row.supersedes_event_id else None,
        is_voided=row.is_voided,
        payload=dict(row.payload or {}),
    )


class AuctionIngestionService:
    """Core orchestrator for idempotent ingestion, event sourcing, analytics, and streaming."""

    def __init__(
        self,
        db_manager: DatabaseManager,
        event_bus: EventBus,
        ws_hub: WebSocketHub,
        analytics: WarRoomAnalyticsEngine,
        data_dir: Path,
        default_franchise: str = "RCB",
    ) -> None:
        self.db_manager = db_manager
        self.event_bus = event_bus
        self.ws_hub = ws_hub
        self.analytics = analytics
        self.data_dir = data_dir
        self.default_franchise = default_franchise.upper()

        self._lock = asyncio.Lock()
        self.initial_state: AuctionState | None = None
        self.state: AuctionState | None = None
        self._events_cache: list[AuctionEventRecord] = []
        self._semantic_seen: dict[tuple[Any, ...], int] = {}

        self.feed_health: dict[str, FeedHealthItem] = {
            "operator_console": FeedHealthItem(
                adapter_name="Operator Fast-Entry Console",
                source=FeedSource.OPERATOR_CONSOLE,
                priority=SOURCE_PRIORITY[FeedSource.OPERATOR_CONSOLE],
                status=FeedHealthStatus.LIVE,
            ),
            "replay_simulator": FeedHealthItem(
                adapter_name="282-Player Replay Simulator",
                source=FeedSource.REPLAY_SIMULATOR,
                priority=SOURCE_PRIORITY[FeedSource.REPLAY_SIMULATOR],
                status=FeedHealthStatus.IDLE,
            ),
            "external_webhook": FeedHealthItem(
                adapter_name="External Feed / Webhook Adapter",
                source=FeedSource.EXTERNAL_WEBHOOK,
                priority=SOURCE_PRIORITY[FeedSource.EXTERNAL_WEBHOOK],
                status=FeedHealthStatus.IDLE,
            ),
        }

    def bootstrap(self, auto_seed: bool = True) -> None:
        self.db_manager.create_tables()
        with self.db_manager.session() as db:
            if auto_seed:
                seed_database(db, self.data_dir, force_reset=False)
            self.initial_state = load_initial_auction_state(db, self.data_dir)
            rows = db.scalars(
                select(AuctionEventModel).order_by(AuctionEventModel.seq_id)
            ).all()
            self._events_cache = [_row_to_record(r) for r in rows]
            self.state = rebuild_state_from_events(self.initial_state, self._events_cache)
            self._rebuild_semantic_index()
            self.analytics.invalidate()

    def _rebuild_semantic_index(self) -> None:
        self._semantic_seen.clear()
        for ev in self._events_cache:
            if ev.is_voided:
                continue
            key = self._semantic_key_from_record(ev)
            if key is not None:
                self._semantic_seen[key] = max(self._semantic_seen.get(key, 0), ev.source_priority)

    @staticmethod
    def _semantic_key(
        etype: EventType,
        player_id: UUID | None,
        franchise_code: str | None,
        payload: dict[str, Any],
    ) -> tuple[Any, ...] | None:
        if etype == EventType.BID_PLACED and player_id:
            return (
                etype.value,
                str(player_id),
                franchise_code,
                int(payload.get("bid_amount_lakhs", 0)),
            )
        if etype == EventType.PLAYER_SOLD and player_id:
            return (
                etype.value,
                str(player_id),
                franchise_code,
                int(payload.get("sold_price_lakhs", 0)),
            )
        if etype == EventType.LOT_OPENED and player_id:
            return (etype.value, str(player_id), str(payload.get("round_type", "REGULAR")))
        return None

    def _semantic_key_from_record(self, ev: AuctionEventRecord) -> tuple[Any, ...] | None:
        return self._semantic_key(ev.event_type, ev.player_id, ev.franchise_code, ev.payload)

    def _record_feed_metric(self, source: FeedSource, ok: bool) -> None:
        key = (
            "operator_console"
            if source == FeedSource.OPERATOR_CONSOLE
            else (
                "replay_simulator"
                if source == FeedSource.REPLAY_SIMULATOR
                else "external_webhook"
            )
        )
        item = self.feed_health[key]
        item.last_event_at = datetime.now(timezone.utc)
        if ok:
            item.events_ingested += 1
            item.status = FeedHealthStatus.LIVE
        else:
            item.errors += 1

    async def ingest_event(
        self,
        draft: AuctionEventDraft,
        broadcast: bool = True,
    ) -> tuple[AuctionEventRecord | None, str]:
        """Idempotently validate, persist, reduce, analyze, and broadcast a live event."""
        async with self._lock:
            assert self.state is not None and self.initial_state is not None
            priority = draft.resolved_priority()

            # 1. Exact UUID idempotency check
            for existing in reversed(self._events_cache[-200:]):
                if existing.event_id == draft.event_id:
                    return existing, "DUPLICATE_EVENT_ID"

            # 2. Semantic deduplication & source-priority gate
            sem_key = self._semantic_key(
                draft.event_type, draft.player_id, draft.franchise_code, draft.payload
            )
            if sem_key is not None and sem_key in self._semantic_seen:
                prev_prio = self._semantic_seen[sem_key]
                if priority <= prev_prio:
                    return None, "DEDUPLICATED_BY_PRIORITY"

            # Stale lower-priority bid behind current bid level
            if (
                draft.event_type == EventType.BID_PLACED
                and self.state.active_lot is not None
                and draft.player_id == self.state.active_lot.player_id
                and priority < SOURCE_PRIORITY[FeedSource.OPERATOR_CONSOLE]
            ):
                bid_amt = int(draft.payload.get("bid_amount_lakhs", 0))
                if bid_amt <= self.state.active_lot.current_bid_lakhs:
                    return None, "STALE_LOWER_PRIORITY_BID"

            # 3. Validate against IPL 2027 rules (skip normal validation for VOID/CORRECT which check target exists)
            if draft.event_type in {EventType.EVENT_VOIDED, EventType.EVENT_CORRECTED}:
                if not draft.supersedes_event_id:
                    raise RuleViolationError(f"{draft.event_type.value} requires supersedes_event_id")
                target_exists = any(e.event_id == draft.supersedes_event_id for e in self._events_cache)
                if not target_exists:
                    raise RuleViolationError(
                        f"supersedes_event_id {draft.supersedes_event_id} not found"
                    )
            else:
                try:
                    self.state.validate_draft(draft)
                except RuleViolationError:
                    self._record_feed_metric(draft.source, ok=False)
                    raise

            # Normalize PLAYER_SOLD winner & price defaults from active lot
            payload = dict(draft.payload)
            franchise_code = draft.franchise_code
            if draft.event_type == EventType.PLAYER_SOLD and self.state.active_lot is not None:
                franchise_code = franchise_code or self.state.active_lot.leading_franchise
                payload.setdefault("sold_price_lakhs", self.state.active_lot.current_bid_lakhs)

            # 4. Append immutable event to PostgreSQL/SQLite
            now = datetime.now(timezone.utc)
            actor_name = (draft.actor_name or "").strip()[:40] or None
            with self.db_manager.session() as db:
                row = AuctionEventModel(
                    event_id=str(draft.event_id),
                    event_type=draft.event_type.value,
                    player_id=str(draft.player_id) if draft.player_id else None,
                    franchise_code=franchise_code,
                    source=draft.source.value,
                    source_priority=priority,
                    actor_name=actor_name,
                    occurred_at=draft.occurred_at,
                    ingested_at=now,
                    payload=payload,
                    supersedes_event_id=(
                        str(draft.supersedes_event_id) if draft.supersedes_event_id else None
                    ),
                    is_voided=False,
                )
                db.add(row)
                if draft.event_type in {EventType.EVENT_VOIDED, EventType.EVENT_CORRECTED}:
                    target_row = db.scalar(
                        select(AuctionEventModel).where(
                            AuctionEventModel.event_id == str(draft.supersedes_event_id)
                        )
                    )
                    if target_row is not None:
                        target_row.is_voided = True
                db.commit()
                db.refresh(row)
                record = _row_to_record(row)

            # 5. Apply to in-memory projection (or deterministically rebuild on VOID/CORRECT)
            self._events_cache.append(record)
            is_resync = record.event_type in {EventType.EVENT_VOIDED, EventType.EVENT_CORRECTED}
            if is_resync:
                # Mark target voided in memory cache too
                for ev in self._events_cache:
                    if ev.event_id == record.supersedes_event_id:
                        ev.is_voided = True
                self.state = rebuild_state_from_events(self.initial_state, self._events_cache)
                self._rebuild_semantic_index()
            else:
                self.state.apply_record(record)
                if sem_key is not None:
                    self._semantic_seen[sem_key] = priority

            roster_changed = is_resync or record.event_type in {
                EventType.PLAYER_SOLD,
                EventType.PLAYER_UNSOLD,
                EventType.LOT_RECALLED_ACCELERATED,
            }
            self.analytics.invalidate(roster_changed=roster_changed)
            self._record_feed_metric(draft.source, ok=True)

            # 6. Sync DB read projections & valuation snapshot
            with self.db_manager.session() as db:
                self._sync_db_projections(db, record, is_resync)
                db.commit()

            # 7. Publish to EventBus (Redis Streams / In-Memory) & WebSocket fan-out
            bus_msg = {
                "type": "state_resync" if is_resync else "event_applied",
                "seq_id": record.seq_id,
                "event": record.model_dump(mode="json"),
            }
            await self.event_bus.publish("auction:events", bus_msg)
            await self.event_bus.set_hot_snapshot(
                "latest_seq",
                {"seq_id": record.seq_id, "updated_at": now.isoformat()},
            )

            if broadcast and self.ws_hub.active_connections > 0:
                await self.ws_hub.broadcast_per_client(
                    lambda fcode: {
                        "type": "state_resync" if is_resync else "war_room_update",
                        "event": record.model_dump(mode="json"),
                        "state": self.build_war_room_state(fcode).model_dump(mode="json"),
                    }
                )

            return record, "RESYNCED" if is_resync else "APPLIED"

    def _sync_db_projections(
        self,
        db: Session,
        record: AuctionEventRecord,
        full_resync: bool,
    ) -> None:
        assert self.state is not None
        if full_resync:
            # Rebuild franchise, player status, and squad_rosters read tables cleanly
            db.execute(delete(SquadRosterModel))
            for f in self.state.franchises.values():
                frow = db.get(FranchiseModel, f.code)
                if frow:
                    frow.remaining_purse_lakhs = f.remaining_purse_lakhs
                    frow.squad_count = f.squad_count
                    frow.overseas_count = f.overseas_count
            for p in self.state.players.values():
                prow = db.get(PlayerModel, str(p.id))
                if prow:
                    prow.auction_status = p.auction_status.value
                if p.auction_status == AuctionStatus.SOLD and p.sold_to_franchise:
                    db.add(
                        SquadRosterModel(
                            franchise_code=p.sold_to_franchise,
                            player_id=str(p.id),
                            acquisition_type="AUCTION",
                            price_lakhs=p.sold_price_lakhs or p.base_price_lakhs,
                            acquired_seq_id=record.seq_id,
                        )
                    )
        else:
            if record.player_id:
                p = self.state.players.get(str(record.player_id))
                prow = db.get(PlayerModel, str(record.player_id))
                if p and prow:
                    prow.auction_status = p.auction_status.value
            if record.event_type == EventType.PLAYER_SOLD and record.player_id:
                p = self.state.players[str(record.player_id)]
                assert p.sold_to_franchise is not None
                f = self.state.franchises[p.sold_to_franchise]
                frow = db.get(FranchiseModel, f.code)
                if frow:
                    frow.remaining_purse_lakhs = f.remaining_purse_lakhs
                    frow.squad_count = f.squad_count
                    frow.overseas_count = f.overseas_count
                db.add(
                    SquadRosterModel(
                        franchise_code=f.code,
                        player_id=str(p.id),
                        acquisition_type="AUCTION",
                        price_lakhs=p.sold_price_lakhs or p.base_price_lakhs,
                        acquired_seq_id=record.seq_id,
                    )
                )

        # Persist ValuationSnapshot for active lot on default war-room franchise
        if self.state.active_lot is not None:
            snap = self.analytics.get_active_valuation(self.state, self.default_franchise)
            if snap is not None:
                db.add(
                    ValuationSnapshotModel(
                        seq_id=record.seq_id,
                        player_id=str(snap.player_id),
                        target_franchise_code=snap.target_franchise_code,
                        current_bid_lakhs=snap.current_bid_lakhs,
                        fair_value_lakhs=snap.fair_value_lakhs,
                        max_bid_ceiling_lakhs=snap.max_bid_ceiling_lakhs,
                        scarcity_multiplier=snap.scarcity_multiplier,
                        rival_threat_scores=[t.model_dump(mode="json") for t in snap.rival_threats[:5]],
                        fallback_targets=[fb.model_dump(mode="json") for fb in snap.fallback_targets],
                    )
                )

    async def reset_auction(self, reseed_from_disk: bool = False) -> None:
        """Reset all live auction events back to seq_id=0 (for dry runs / data reloads)."""
        async with self._lock:
            with self.db_manager.session() as db:
                if reseed_from_disk:
                    seed_database(db, self.data_dir, force_reset=True)
                else:
                    db.execute(delete(ValuationSnapshotModel))
                    db.execute(delete(SquadRosterModel))
                    db.execute(delete(AuctionEventModel))
                    for frow in db.scalars(select(FranchiseModel)).all():
                        frow.remaining_purse_lakhs = frow.initial_remaining_purse_lakhs
                        frow.squad_count = frow.retained_indian_count + frow.retained_overseas_count
                        frow.overseas_count = frow.retained_overseas_count
                    for prow in db.scalars(select(PlayerModel)).all():
                        prow.auction_status = AuctionStatus.UPCOMING.value
                    db.commit()
                self.initial_state = load_initial_auction_state(db, self.data_dir)

            self._events_cache = []
            self._semantic_seen.clear()
            self.state = rebuild_state_from_events(self.initial_state, [])
            self.analytics.invalidate()

            if self.ws_hub.active_connections > 0:
                await self.ws_hub.broadcast_per_client(
                    lambda fcode: {
                        "type": "state_resync",
                        "event": None,
                        "state": self.build_war_room_state(fcode).model_dump(mode="json"),
                    }
                )

    def get_events_since(self, since_seq: int = 0, limit: int = 200) -> list[AuctionEventRecord]:
        filtered = [e for e in self._events_cache if e.seq_id > since_seq]
        return filtered[-limit:] if limit > 0 else filtered

    def get_user_contributions(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for ev in self._events_cache:
            if ev.actor_name:
                counts[ev.actor_name] = counts.get(ev.actor_name, 0) + 1
        return dict(sorted(counts.items(), key=lambda kv: kv[1], reverse=True))

    def build_war_room_state(self, target_franchise_code: str | None = None) -> WarRoomStateResponse:
        assert self.state is not None
        code = (target_franchise_code or self.default_franchise).upper()
        if code not in self.state.franchises:
            code = self.default_franchise

        scarcity = self.analytics.get_scarcity_radar(self.state)
        franchises = self.analytics.get_franchise_views(self.state)
        active_val = self.analytics.get_active_valuation(self.state, code)
        contributions = self.get_user_contributions()

        return WarRoomStateResponse(
            seq_id=self.state.last_seq_id,
            target_franchise_code=code,
            active_lot=self.state.active_lot.to_view(self.state.config) if self.state.active_lot else None,
            active_valuation=active_val,
            franchises=franchises,
            scarcity=scarcity,
            recent_events=self._events_cache[-50:],
            feed_health=list(self.feed_health.values()),
            online_users=self.ws_hub.list_online_users(contributions),
            user_contributions=contributions,
            auction_summary=self.analytics.build_auction_summary(self.state),
        )
