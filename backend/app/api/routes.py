from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.domain.enums import AuctionStatus, EventType
from app.domain.rules import RuleViolationError

router = APIRouter()
STATIC_INDEX = Path(__file__).resolve().parents[1] / "static" / "index.html"


def _resolve_actor(body_actor: str | None, header_actor: str | None) -> str:
    raw = (body_actor or header_actor or "").strip()
    return raw[:40] if raw else "Guest"


@router.get("/", include_in_schema=False)
async def war_room_ui() -> FileResponse:
    return FileResponse(STATIC_INDEX)


class OpenLotRequest(BaseModel):
    player_id: UUID | None = None
    lot_number: int | None = None
    round_type: str = "REGULAR"
    actor_name: str | None = None


class PlaceBidRequest(BaseModel):
    franchise_code: str
    bid_amount_lakhs: int | None = None
    actor_name: str | None = None


class SellLotRequest(BaseModel):
    franchise_code: str | None = None
    sold_price_lakhs: int | None = None
    actor_name: str | None = None


class VoidEventRequest(BaseModel):
    reason: str = "Operator correction"
    actor_name: str | None = None


class CorrectEventRequest(BaseModel):
    corrected_event_type: EventType = EventType.BID_PLACED
    player_id: UUID | None = None
    franchise_code: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    actor_name: str | None = None


class ReplayStartRequest(BaseModel):
    speed: float = Field(default=2.0, ge=0.5, le=50.0)
    actor_name: str | None = None


class PollConfigRequest(BaseModel):
    url: str
    interval_seconds: float = Field(default=3.0, ge=1.0, le=60.0)


@router.get("/api/health")
async def health(request: Request) -> dict[str, Any]:
    ctx = request.app.state.ctx
    return {
        "status": "ok",
        "seq_id": ctx.ingestion.state.last_seq_id,
        "ws_clients": ctx.ws_hub.active_connections,
        "online_users": [
            u.model_dump(mode="json")
            for u in ctx.ws_hub.list_online_users(ctx.ingestion.get_user_contributions())
        ],
        "replay": ctx.replay.status(),
    }


@router.get("/api/state")
async def get_war_room_state(
    request: Request,
    franchise: str = Query(default="RCB", description="Active war-room franchise code"),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    return ctx.ingestion.build_war_room_state(franchise).model_dump(mode="json")


@router.get("/api/analytics/war-room/{franchise_code}")
async def get_franchise_war_room(request: Request, franchise_code: str) -> dict[str, Any]:
    ctx = request.app.state.ctx
    code = franchise_code.upper()
    if code not in ctx.ingestion.state.franchises:
        raise HTTPException(status_code=404, detail=f"Unknown franchise: {code}")
    return ctx.ingestion.build_war_room_state(code).model_dump(mode="json")


@router.get("/api/analytics/scarcity")
async def get_scarcity_radar(request: Request) -> dict[str, Any]:
    ctx = request.app.state.ctx
    return ctx.analytics.get_scarcity_radar(ctx.ingestion.state).model_dump(mode="json")


@router.get("/api/franchises")
async def list_franchises(request: Request) -> list[dict[str, Any]]:
    ctx = request.app.state.ctx
    return [f.model_dump(mode="json") for f in ctx.analytics.get_franchise_views(ctx.ingestion.state)]


@router.get("/api/franchises/{franchise_code}/squad")
async def get_franchise_squad(request: Request, franchise_code: str) -> dict[str, Any]:
    ctx = request.app.state.ctx
    code = franchise_code.upper()
    state = ctx.ingestion.state
    if code not in state.franchises:
        raise HTTPException(status_code=404, detail=f"Unknown franchise: {code}")
    f = state.franchises[code]
    acquired = [
        state.players[str(pid)].to_view().model_dump(mode="json")
        for pid in f.acquired_player_ids
        if str(pid) in state.players
    ]
    return {
        "franchise": f.to_view(state.config).model_dump(mode="json"),
        "retained_players": [p.model_dump(mode="json") for p in f.retained_players],
        "acquired_players": acquired,
    }


@router.get("/api/players")
async def list_players(
    request: Request,
    status: AuctionStatus | None = None,
    archetype: str | None = None,
    is_overseas: bool | None = None,
    search: str | None = None,
    limit: int = Query(default=300, ge=1, le=500),
) -> list[dict[str, Any]]:
    ctx = request.app.state.ctx
    players = sorted(ctx.ingestion.state.players.values(), key=lambda p: p.lot_number)
    out = []
    for p in players:
        if status is not None and p.auction_status != status:
            continue
        if is_overseas is not None and p.is_overseas != is_overseas:
            continue
        if archetype and archetype not in p.tactical_archetypes:
            continue
        if search and search.lower() not in p.full_name.lower():
            continue
        out.append(p.to_view().model_dump(mode="json"))
        if len(out) >= limit:
            break
    return out


@router.get("/api/events")
async def list_events(
    request: Request,
    since_seq: int = Query(default=0, ge=0),
    actor_name: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> list[dict[str, Any]]:
    ctx = request.app.state.ctx
    events = ctx.ingestion.get_events_since(since_seq, limit=0)
    if actor_name:
        target = actor_name.strip().lower()
        events = [e for e in events if (e.actor_name or "").lower() == target]
    if limit > 0:
        events = events[-limit:]
    return [e.model_dump(mode="json") for e in events]


@router.get("/api/feeds/health")
async def get_feed_health(request: Request) -> list[dict[str, Any]]:
    ctx = request.app.state.ctx
    return [item.model_dump(mode="json") for item in ctx.ingestion.feed_health.values()]


@router.get("/api/presence")
async def get_presence(request: Request) -> dict[str, Any]:
    ctx = request.app.state.ctx
    contributions = ctx.ingestion.get_user_contributions()
    return {
        "online_users": [
            u.model_dump(mode="json") for u in ctx.ws_hub.list_online_users(contributions)
        ],
        "user_contributions": contributions,
    }


# --- Operator Fast-Entry Endpoints (Priority 100, Multiplayer Attributed) ---


@router.post("/api/operator/lot/open")
async def operator_open_lot(
    request: Request,
    body: OpenLotRequest,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(body.actor_name, x_user_name)
    try:
        rec, status = await ctx.operator.open_lot(
            player_id=body.player_id,
            lot_number=body.lot_number,
            round_type=body.round_type,
            actor_name=actor,
        )
        return {"status": status, "event": rec.model_dump(mode="json") if rec else None}
    except (RuleViolationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/operator/bid")
async def operator_place_bid(
    request: Request,
    body: PlaceBidRequest,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(body.actor_name, x_user_name)
    try:
        rec, status = await ctx.operator.place_bid(
            franchise_code=body.franchise_code,
            bid_amount_lakhs=body.bid_amount_lakhs,
            actor_name=actor,
        )
        return {"status": status, "event": rec.model_dump(mode="json") if rec else None}
    except (RuleViolationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/operator/lot/sell")
async def operator_sell_lot(
    request: Request,
    body: SellLotRequest,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(body.actor_name, x_user_name)
    try:
        rec, status = await ctx.operator.sell_active_lot(
            franchise_code=body.franchise_code,
            sold_price_lakhs=body.sold_price_lakhs,
            actor_name=actor,
        )
        return {"status": status, "event": rec.model_dump(mode="json") if rec else None}
    except (RuleViolationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/operator/lot/unsold")
async def operator_mark_unsold(
    request: Request,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(None, x_user_name)
    try:
        rec, status = await ctx.operator.mark_unsold(actor_name=actor)
        return {"status": status, "event": rec.model_dump(mode="json") if rec else None}
    except (RuleViolationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/operator/lot/{player_id}/recall")
async def operator_recall_player(
    request: Request,
    player_id: UUID,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(None, x_user_name)
    try:
        rec, status = await ctx.operator.recall_player(player_id, actor_name=actor)
        return {"status": status, "event": rec.model_dump(mode="json") if rec else None}
    except (RuleViolationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/operator/events/{event_id}/void")
async def operator_void_event(
    request: Request,
    event_id: UUID,
    body: VoidEventRequest,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(body.actor_name, x_user_name)
    try:
        rec, status = await ctx.operator.void_event(
            event_id,
            reason=body.reason,
            actor_name=actor,
        )
        return {"status": status, "event": rec.model_dump(mode="json") if rec else None}
    except (RuleViolationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/operator/events/{event_id}/correct")
async def operator_correct_event(
    request: Request,
    event_id: UUID,
    body: CorrectEventRequest,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(body.actor_name, x_user_name)
    try:
        rec, status = await ctx.operator.correct_event(
            target_event_id=event_id,
            corrected_event_type=body.corrected_event_type,
            player_id=body.player_id,
            franchise_code=body.franchise_code,
            payload=body.payload,
            actor_name=actor,
        )
        return {"status": status, "event": rec.model_dump(mode="json") if rec else None}
    except (RuleViolationError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# --- External Live Feed Endpoints (Priority 50) ---


@router.post("/api/feeds/webhook")
async def ingest_external_webhook(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
    ctx = request.app.state.ctx
    try:
        rec, status = await ctx.external.ingest_webhook(payload)
        return {"status": status, "event": rec.model_dump(mode="json") if rec else None}
    except (RuleViolationError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/feeds/poll/start")
async def start_external_poll(request: Request, body: PollConfigRequest) -> dict[str, Any]:
    ctx = request.app.state.ctx
    await ctx.external.start_polling(body.url, body.interval_seconds)
    return {"status": "polling_started", "url": body.url}


@router.post("/api/feeds/poll/stop")
async def stop_external_poll(request: Request) -> dict[str, Any]:
    ctx = request.app.state.ctx
    await ctx.external.stop()
    return {"status": "polling_stopped"}


# --- Replay Simulator Controls (Priority 80) ---


@router.get("/api/replay/status")
async def replay_status(request: Request) -> dict[str, Any]:
    return request.app.state.ctx.replay.status()


@router.post("/api/replay/start")
async def replay_start(
    request: Request,
    body: ReplayStartRequest,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(body.actor_name, x_user_name)
    await ctx.replay.start(speed=body.speed, actor_name=actor)
    return ctx.replay.status()


@router.post("/api/replay/pause")
async def replay_pause(request: Request) -> dict[str, Any]:
    ctx = request.app.state.ctx
    await ctx.replay.stop()
    return ctx.replay.status()


@router.post("/api/replay/step")
async def replay_step(
    request: Request,
    x_user_name: str | None = Header(default=None),
) -> dict[str, Any]:
    ctx = request.app.state.ctx
    actor = _resolve_actor(None, x_user_name)
    rec = await ctx.replay.step_once(broadcast=True, actor_name=actor)
    return {
        "event": rec.model_dump(mode="json") if rec else None,
        "status": ctx.replay.status(),
    }


@router.post("/api/replay/reset")
async def replay_reset(request: Request, reseed: bool = False) -> dict[str, Any]:
    ctx = request.app.state.ctx
    await ctx.replay.stop()
    await ctx.ingestion.reset_auction(reseed_from_disk=reseed)
    return {"status": "reset", "seq_id": ctx.ingestion.state.last_seq_id}


# --- Real-Time Multiplayer War-Room WebSocket ---


@router.websocket("/ws/auction")
async def auction_websocket(
    websocket: WebSocket,
    franchise: str = Query(default="RCB"),
    since_seq: int = Query(default=0),
    user_name: str = Query(default="Guest"),
) -> None:
    ctx = websocket.app.state.ctx
    client = await ctx.ws_hub.connect(websocket, franchise, user_name=user_name)
    try:
        # Send immediate initial snapshot + missed events since `since_seq`
        missed = ctx.ingestion.get_events_since(since_seq, limit=100)
        await websocket.send_json(
            {
                "type": "initial_sync",
                "client_id": client.client_id,
                "missed_events": [e.model_dump(mode="json") for e in missed],
                "state": ctx.ingestion.build_war_room_state(client.war_room_franchise).model_dump(
                    mode="json"
                ),
            }
        )
        # Notify all other connected players in the shared room that this user joined
        await ctx.ws_hub.broadcast_presence(ctx.ingestion.get_user_contributions())

        while True:
            msg = await websocket.receive_json()
            action = msg.get("action")
            if action == "switch_franchise" and msg.get("franchise_code"):
                ctx.ws_hub.set_franchise(client, str(msg["franchise_code"]))
                await websocket.send_json(
                    {
                        "type": "franchise_switched",
                        "state": ctx.ingestion.build_war_room_state(
                            client.war_room_franchise
                        ).model_dump(mode="json"),
                    }
                )
                await ctx.ws_hub.broadcast_presence(ctx.ingestion.get_user_contributions())
            elif action == "set_user_name" and msg.get("user_name"):
                ctx.ws_hub.set_user_name(client, str(msg["user_name"]))
                await ctx.ws_hub.broadcast_presence(ctx.ingestion.get_user_contributions())
            elif action == "ping":
                await websocket.send_json({"type": "pong", "seq_id": ctx.ingestion.state.last_seq_id})
    except WebSocketDisconnect:
        ctx.ws_hub.disconnect(client)
        await ctx.ws_hub.broadcast_presence(ctx.ingestion.get_user_contributions())
    except Exception:
        ctx.ws_hub.disconnect(client)
        await ctx.ws_hub.broadcast_presence(ctx.ingestion.get_user_contributions())
