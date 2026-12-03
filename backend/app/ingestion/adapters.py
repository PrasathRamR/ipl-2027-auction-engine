from __future__ import annotations

import asyncio
import logging
import random
from typing import Any, Protocol
from uuid import UUID

import httpx

from app.analytics.gap_analyzer import compute_franchise_gap_urgency, marginal_squad_gain
from app.analytics.valuation import player_live_fair_value, snap_lakhs
from app.domain.enums import (
    AuctionStatus,
    EventType,
    FeedHealthStatus,
    FeedSource,
)
from app.domain.rules import max_legal_bid, next_minimum_bid
from app.domain.schemas import AuctionEventDraft, AuctionEventRecord
from app.ingestion.service import AuctionIngestionService

logger = logging.getLogger(__name__)


class FeedAdapter(Protocol):
    name: str
    source: FeedSource

    async def start(self) -> None: ...
    async def stop(self) -> None: ...


class OperatorConsoleAdapter:
    """Priority-100 fast-entry adapter for keyboard-driven war-room operators."""

    name = "operator_console"
    source = FeedSource.OPERATOR_CONSOLE

    def __init__(self, ingestion: AuctionIngestionService) -> None:
        self.ingestion = ingestion

    async def start(self) -> None:
        self.ingestion.feed_health["operator_console"].status = FeedHealthStatus.LIVE

    async def stop(self) -> None:
        return None

    async def open_lot(
        self,
        player_id: UUID | None = None,
        lot_number: int | None = None,
        round_type: str = "REGULAR",
        actor_name: str | None = None,
    ) -> tuple[AuctionEventRecord | None, str]:
        assert self.ingestion.state is not None
        pid = player_id
        if pid is None and lot_number is not None:
            for p in self.ingestion.state.players.values():
                if p.lot_number == lot_number:
                    pid = p.id
                    break
        if pid is None:
            # Open next UPCOMING or RECALLED lot in lot_number order
            candidates = sorted(
                (
                    p
                    for p in self.ingestion.state.players.values()
                    if p.auction_status in {AuctionStatus.UPCOMING, AuctionStatus.RECALLED}
                ),
                key=lambda x: x.lot_number,
            )
            if not candidates:
                raise ValueError("No upcoming or recalled players remaining in pool")
            pid = candidates[0].id

        draft = AuctionEventDraft(
            event_type=EventType.LOT_OPENED,
            source=self.source,
            actor_name=actor_name,
            player_id=pid,
            payload={"round_type": round_type},
        )
        return await self.ingestion.ingest_event(draft)

    async def place_bid(
        self,
        franchise_code: str,
        bid_amount_lakhs: int | None = None,
        actor_name: str | None = None,
    ) -> tuple[AuctionEventRecord | None, str]:
        assert self.ingestion.state is not None
        lot = self.ingestion.state.active_lot
        if lot is None:
            raise ValueError("No active lot on the hammer")
        amount = bid_amount_lakhs
        if amount is None:
            amount = next_minimum_bid(
                lot.base_price_lakhs,
                lot.current_bid_lakhs,
                lot.bid_count,
                self.ingestion.state.config,
            )
        draft = AuctionEventDraft(
            event_type=EventType.BID_PLACED,
            source=self.source,
            actor_name=actor_name,
            player_id=lot.player_id,
            franchise_code=franchise_code.upper(),
            payload={
                "lot_number": lot.lot_number,
                "bid_amount_lakhs": amount,
                "previous_bid_lakhs": lot.current_bid_lakhs,
                "round_type": lot.round_type,
            },
        )
        return await self.ingestion.ingest_event(draft)

    async def sell_active_lot(
        self,
        franchise_code: str | None = None,
        sold_price_lakhs: int | None = None,
        actor_name: str | None = None,
    ) -> tuple[AuctionEventRecord | None, str]:
        assert self.ingestion.state is not None
        lot = self.ingestion.state.active_lot
        if lot is None:
            raise ValueError("No active lot to sell")
        winner = (franchise_code or lot.leading_franchise or "").upper()
        price = sold_price_lakhs if sold_price_lakhs is not None else lot.current_bid_lakhs
        draft = AuctionEventDraft(
            event_type=EventType.PLAYER_SOLD,
            source=self.source,
            actor_name=actor_name,
            player_id=lot.player_id,
            franchise_code=winner,
            payload={"lot_number": lot.lot_number, "sold_price_lakhs": price},
        )
        return await self.ingestion.ingest_event(draft)

    async def mark_unsold(
        self,
        actor_name: str | None = None,
    ) -> tuple[AuctionEventRecord | None, str]:
        assert self.ingestion.state is not None
        lot = self.ingestion.state.active_lot
        if lot is None:
            raise ValueError("No active lot to mark unsold")
        draft = AuctionEventDraft(
            event_type=EventType.PLAYER_UNSOLD,
            source=self.source,
            actor_name=actor_name,
            player_id=lot.player_id,
            payload={"lot_number": lot.lot_number},
        )
        return await self.ingestion.ingest_event(draft)

    async def recall_player(
        self,
        player_id: UUID,
        actor_name: str | None = None,
    ) -> tuple[AuctionEventRecord | None, str]:
        draft = AuctionEventDraft(
            event_type=EventType.LOT_RECALLED_ACCELERATED,
            source=self.source,
            actor_name=actor_name,
            player_id=player_id,
            payload={"round_type": "ACCELERATED"},
        )
        return await self.ingestion.ingest_event(draft)

    async def void_event(
        self,
        target_event_id: UUID,
        reason: str = "Operator correction",
        actor_name: str | None = None,
    ) -> tuple[AuctionEventRecord | None, str]:
        draft = AuctionEventDraft(
            event_type=EventType.EVENT_VOIDED,
            source=self.source,
            actor_name=actor_name,
            supersedes_event_id=target_event_id,
            payload={"reason": reason},
        )
        return await self.ingestion.ingest_event(draft)

    async def correct_event(
        self,
        target_event_id: UUID,
        corrected_event_type: EventType,
        player_id: UUID | None,
        franchise_code: str | None,
        payload: dict[str, Any],
        actor_name: str | None = None,
    ) -> tuple[AuctionEventRecord | None, str]:
        merged = dict(payload)
        merged["corrected_event_type"] = corrected_event_type.value
        draft = AuctionEventDraft(
            event_type=EventType.EVENT_CORRECTED,
            source=self.source,
            actor_name=actor_name,
            player_id=player_id,
            franchise_code=franchise_code.upper() if franchise_code else None,
            supersedes_event_id=target_event_id,
            payload=merged,
        )
        return await self.ingestion.ingest_event(draft)


class ReplaySimulatorAdapter:
    """Priority-80 stochastic 282-player IPL 2027 mini-auction live replay simulator."""

    name = "replay_simulator"
    source = FeedSource.REPLAY_SIMULATOR

    def __init__(self, ingestion: AuctionIngestionService, seed: int = 2027) -> None:
        self.ingestion = ingestion
        self._rng = random.Random(seed)
        self._task: asyncio.Task[None] | None = None
        self.running: bool = False
        self.speed: float = 2.0
        self.triggered_by: str | None = None
        self._lot_ceilings: dict[str, dict[str, int]] = {}

    async def start(self, speed: float = 2.0, actor_name: str | None = None) -> None:
        self.speed = max(0.5, min(50.0, speed))
        if actor_name:
            self.triggered_by = actor_name
        if self.running and self._task and not self._task.done():
            return
        self.running = True
        self.ingestion.feed_health["replay_simulator"].status = FeedHealthStatus.LIVE
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self.running = False
        self.ingestion.feed_health["replay_simulator"].status = FeedHealthStatus.IDLE
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    def set_speed(self, speed: float) -> None:
        self.speed = max(0.5, min(50.0, speed))

    def status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "speed": self.speed,
            "seq_id": self.ingestion.state.last_seq_id if self.ingestion.state else 0,
        }

    def _compute_simulated_ceilings(self, player_id_str: str) -> dict[str, int]:
        assert self.ingestion.state is not None
        state = self.ingestion.state
        player = state.players[player_id_str]
        radar = self.ingestion.analytics.get_scarcity_radar(state)
        fair_val, _ = player_live_fair_value(player, radar)

        ceilings: dict[str, int] = {}
        for code, f in state.franchises.items():
            legal = max_legal_bid(
                f.remaining_purse_lakhs,
                f.squad_count,
                f.overseas_count,
                player.is_overseas,
                state.config,
            )
            if legal < player.base_price_lakhs:
                ceilings[code] = 0
                continue
            urg = compute_franchise_gap_urgency(f, state.config)
            gain = marginal_squad_gain(f, player, state.config, urg)
            # Add realistic war-room noise (+/- 18%) so bidding wars feel authentic
            noise = self._rng.uniform(0.82, 1.18)
            raw_ceil = fair_val * (0.62 + 0.68 * min(1.35, gain)) * noise
            # Teams with no urgent need and low VORP player often pass at base
            if gain < 0.34 and self._rng.random() < 0.65:
                ceilings[code] = 0
            else:
                ceilings[code] = min(legal, snap_lakhs(raw_ceil, 0))
        return ceilings

    async def step_once(
        self,
        broadcast: bool = True,
        actor_name: str | None = None,
    ) -> AuctionEventRecord | None:
        """Advance the simulated auction by exactly one canonical event."""
        assert self.ingestion.state is not None
        state = self.ingestion.state
        sim_actor = (
            f"Sim ({actor_name or self.triggered_by})"
            if (actor_name or self.triggered_by)
            else "Replay Sim"
        )

        # Stop if every team is full or no open slots remain
        total_open = sum(
            max(0, state.config.max_squad_size - f.squad_count)
            for f in state.franchises.values()
        )
        if total_open == 0 and state.active_lot is None:
            self.running = False
            self.ingestion.feed_health["replay_simulator"].status = FeedHealthStatus.IDLE
            return None

        # 1. If no active lot, open the next UPCOMING / RECALLED player
        if state.active_lot is None:
            upcoming = sorted(
                (
                    p
                    for p in state.players.values()
                    if p.auction_status in {AuctionStatus.UPCOMING, AuctionStatus.RECALLED}
                ),
                key=lambda x: x.lot_number,
            )
            if not upcoming:
                self.running = False
                self.ingestion.feed_health["replay_simulator"].status = FeedHealthStatus.IDLE
                return None

            nxt = upcoming[0]
            self._lot_ceilings[str(nxt.id)] = self._compute_simulated_ceilings(str(nxt.id))
            rec, _ = await self.ingestion.ingest_event(
                AuctionEventDraft(
                    event_type=EventType.LOT_OPENED,
                    source=self.source,
                    actor_name=sim_actor,
                    player_id=nxt.id,
                    payload={"lot_number": nxt.lot_number, "round_type": "REGULAR"},
                ),
                broadcast=broadcast,
            )
            return rec

        # 2. Active lot exists — find eligible franchises willing to bid at next_min_bid
        lot = state.active_lot
        pid_str = str(lot.player_id)
        if pid_str not in self._lot_ceilings:
            self._lot_ceilings[pid_str] = self._compute_simulated_ceilings(pid_str)
        ceilings = self._lot_ceilings[pid_str]

        next_bid = next_minimum_bid(
            lot.base_price_lakhs,
            lot.current_bid_lakhs,
            lot.bid_count,
            state.config,
        )
        player = state.players[pid_str]
        willing: list[tuple[str, int]] = []
        for code, f in state.franchises.items():
            if code == lot.leading_franchise:
                continue
            legal = max_legal_bid(
                f.remaining_purse_lakhs,
                f.squad_count,
                f.overseas_count,
                player.is_overseas,
                state.config,
            )
            if legal >= next_bid and ceilings.get(code, 0) >= next_bid:
                willing.append((code, ceilings[code]))

        if willing:
            # Weight choice toward teams with higher headroom
            weights = [max(10, c - next_bid + 25) for _, c in willing]
            bidder = self._rng.choices([code for code, _ in willing], weights=weights, k=1)[0]
            rec, _ = await self.ingestion.ingest_event(
                AuctionEventDraft(
                    event_type=EventType.BID_PLACED,
                    source=self.source,
                    actor_name=sim_actor,
                    player_id=lot.player_id,
                    franchise_code=bidder,
                    payload={
                        "lot_number": lot.lot_number,
                        "bid_amount_lakhs": next_bid,
                        "previous_bid_lakhs": lot.current_bid_lakhs,
                        "round_type": lot.round_type,
                    },
                ),
                broadcast=broadcast,
            )
            return rec

        # 3. No more bidders — hammer drops!
        self._lot_ceilings.pop(pid_str, None)
        if lot.bid_count > 0 and lot.leading_franchise:
            rec, _ = await self.ingestion.ingest_event(
                AuctionEventDraft(
                    event_type=EventType.PLAYER_SOLD,
                    source=self.source,
                    actor_name=sim_actor,
                    player_id=lot.player_id,
                    franchise_code=lot.leading_franchise,
                    payload={
                        "lot_number": lot.lot_number,
                        "sold_price_lakhs": lot.current_bid_lakhs,
                    },
                ),
                broadcast=broadcast,
            )
            return rec

        rec, _ = await self.ingestion.ingest_event(
            AuctionEventDraft(
                event_type=EventType.PLAYER_UNSOLD,
                source=self.source,
                actor_name=sim_actor,
                player_id=lot.player_id,
                payload={"lot_number": lot.lot_number},
            ),
            broadcast=broadcast,
        )
        return rec

    async def _loop(self) -> None:
        try:
            while self.running:
                rec = await self.step_once(broadcast=True)
                if rec is None:
                    break
                delay = max(0.05, 1.4 / self.speed)
                await asyncio.sleep(delay)
        except asyncio.CancelledError:
            return
        except Exception:
            logger.exception("Replay simulator loop error")
            self.running = False
            self.ingestion.feed_health["replay_simulator"].status = FeedHealthStatus.DEGRADED


class ExternalWebhookPollingAdapter:
    """Priority-50 adapter accepting inbound JSON webhooks or polling external ticker APIs."""

    name = "external_webhook"
    source = FeedSource.EXTERNAL_WEBHOOK

    def __init__(self, ingestion: AuctionIngestionService) -> None:
        self.ingestion = ingestion
        self._poll_task: asyncio.Task[None] | None = None
        self._poll_url: str | None = None

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass
            self._poll_task = None

    def normalize_payload(self, raw: dict[str, Any]) -> AuctionEventDraft:
        """Normalize external ticker/API JSON into canonical AuctionEventDraft."""
        assert self.ingestion.state is not None
        etype = EventType(str(raw["event_type"]).upper())

        pid: UUID | None = None
        if raw.get("player_id"):
            pid = UUID(str(raw["player_id"]))
        elif raw.get("lot_number") is not None:
            lot_n = int(raw["lot_number"])
            for p in self.ingestion.state.players.values():
                if p.lot_number == lot_n:
                    pid = p.id
                    break
        elif raw.get("player_name"):
            target = str(raw["player_name"]).strip().lower()
            for p in self.ingestion.state.players.values():
                if p.full_name.lower() == target:
                    pid = p.id
                    break

        fcode = str(raw["franchise_code"]).upper() if raw.get("franchise_code") else None
        payload = dict(raw.get("payload") or {})
        if "bid_amount_lakhs" in raw:
            payload["bid_amount_lakhs"] = int(raw["bid_amount_lakhs"])
        if "sold_price_lakhs" in raw:
            payload["sold_price_lakhs"] = int(raw["sold_price_lakhs"])

        return AuctionEventDraft(
            event_type=etype,
            source=self.source,
            actor_name=str(raw["actor_name"]).strip()[:40] if raw.get("actor_name") else "External Feed",
            player_id=pid,
            franchise_code=fcode,
            payload=payload,
        )

    async def ingest_webhook(self, raw: dict[str, Any]) -> tuple[AuctionEventRecord | None, str]:
        draft = self.normalize_payload(raw)
        return await self.ingestion.ingest_event(draft)

    async def start_polling(self, url: str, interval_seconds: float = 3.0) -> None:
        await self.stop()
        self._poll_url = url
        self.ingestion.feed_health["external_webhook"].status = FeedHealthStatus.LIVE
        self._poll_task = asyncio.create_task(self._poll_loop(url, max(1.0, interval_seconds)))

    async def _poll_loop(self, url: str, interval_seconds: float) -> None:
        async with httpx.AsyncClient(timeout=5.0) as client:
            while True:
                try:
                    resp = await client.get(url)
                    resp.raise_for_status()
                    data = resp.json()
                    events = data if isinstance(data, list) else data.get("events", [])
                    for item in events:
                        try:
                            await self.ingest_webhook(item)
                        except Exception as exc:
                            logger.debug("Skipped external polled event: %s", exc)
                    self.ingestion.feed_health["external_webhook"].status = FeedHealthStatus.LIVE
                except asyncio.CancelledError:
                    return
                except Exception as exc:
                    logger.warning("External feed poll failed: %s", exc)
                    self.ingestion.feed_health["external_webhook"].status = FeedHealthStatus.DEGRADED
                    self.ingestion.feed_health["external_webhook"].errors += 1
                await asyncio.sleep(interval_seconds)
