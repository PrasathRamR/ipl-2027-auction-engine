from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import WebSocket

from app.domain.schemas import OnlineUserView

logger = logging.getLogger(__name__)


def normalize_user_name(raw: str | None) -> str:
    cleaned = (raw or "").strip()
    if not cleaned:
        return "Guest"
    return cleaned[:40]


@dataclass
class ClientConnection:
    websocket: WebSocket
    war_room_franchise: str
    user_name: str = "Guest"
    client_id: str = field(default_factory=lambda: uuid4().hex[:8])
    connected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class WebSocketHub:
    """Manages live multiplayer War-Room connections, presence roster, and broadcasts."""

    def __init__(self) -> None:
        self._clients: list[ClientConnection] = []

    async def connect(
        self,
        websocket: WebSocket,
        war_room_franchise: str,
        user_name: str | None = None,
    ) -> ClientConnection:
        await websocket.accept()
        client = ClientConnection(
            websocket=websocket,
            war_room_franchise=war_room_franchise.upper(),
            user_name=normalize_user_name(user_name),
        )
        self._clients.append(client)
        return client

    def disconnect(self, client: ClientConnection) -> None:
        if client in self._clients:
            self._clients.remove(client)

    def set_franchise(self, client: ClientConnection, franchise_code: str) -> None:
        client.war_room_franchise = franchise_code.upper()

    def set_user_name(self, client: ClientConnection, user_name: str) -> None:
        client.user_name = normalize_user_name(user_name)

    @property
    def active_connections(self) -> int:
        return len(self._clients)

    def list_online_users(
        self,
        contributions: dict[str, int] | None = None,
    ) -> list[OnlineUserView]:
        counts = contributions or {}
        return [
            OnlineUserView(
                client_id=c.client_id,
                user_name=c.user_name,
                war_room_franchise=c.war_room_franchise,
                connected_at=c.connected_at,
                actions_count=counts.get(c.user_name, 0),
            )
            for c in self._clients
        ]

    async def broadcast_presence(
        self,
        contributions: dict[str, int] | None = None,
    ) -> None:
        online = [u.model_dump(mode="json") for u in self.list_online_users(contributions)]
        await self.broadcast_raw(
            {
                "type": "presence_update",
                "online_users": online,
                "user_contributions": contributions or {},
            }
        )

    async def broadcast_raw(self, payload: dict[str, Any]) -> None:
        stale: list[ClientConnection] = []
        for client in list(self._clients):
            try:
                await client.websocket.send_json(payload)
            except Exception:
                stale.append(client)
        for client in stale:
            self.disconnect(client)

    async def broadcast_per_client(
        self,
        payload_builder: Any,
    ) -> None:
        """Build franchise-specific war-room frames and push to each connected client."""
        cache: dict[str, dict[str, Any]] = {}
        stale: list[ClientConnection] = []
        for client in list(self._clients):
            fcode = client.war_room_franchise
            if fcode not in cache:
                cache[fcode] = payload_builder(fcode)
            try:
                await client.websocket.send_json(cache[fcode])
            except Exception:
                stale.append(client)
        for client in stale:
            self.disconnect(client)
