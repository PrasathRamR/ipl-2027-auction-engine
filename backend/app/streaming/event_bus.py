from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

logger = logging.getLogger(__name__)

MessageHandler = Callable[[dict[str, Any]], Awaitable[None]]


class EventBus(Protocol):
    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    async def publish(self, channel: str, message: dict[str, Any]) -> None: ...
    async def set_hot_snapshot(self, key: str, payload: dict[str, Any]) -> None: ...
    async def get_hot_snapshot(self, key: str) -> dict[str, Any] | None: ...
    def subscribe(self, handler: MessageHandler) -> None: ...


class InMemoryEventBus:
    """Zero-dependency async event bus & hot cache for local dev and tests."""

    def __init__(self) -> None:
        self._handlers: list[MessageHandler] = []
        self._cache: dict[str, dict[str, Any]] = {}
        self.stream_log: list[dict[str, Any]] = []

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    def subscribe(self, handler: MessageHandler) -> None:
        self._handlers.append(handler)

    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        envelope = {"channel": channel, "message": message}
        self.stream_log.append(envelope)
        if len(self.stream_log) > 2000:
            self.stream_log = self.stream_log[-1000:]
        for handler in list(self._handlers):
            try:
                await handler(message)
            except Exception:
                logger.exception("EventBus subscriber failed")

    async def set_hot_snapshot(self, key: str, payload: dict[str, Any]) -> None:
        self._cache[key] = payload

    async def get_hot_snapshot(self, key: str) -> dict[str, Any] | None:
        return self._cache.get(key)


class RedisEventBus:
    """Redis Streams + Pub/Sub event bus with hot snapshot caching."""

    def __init__(self, redis_url: str, stream_name: str = "auction:events") -> None:
        self.redis_url = redis_url
        self.stream_name = stream_name
        self._handlers: list[MessageHandler] = []
        self._redis: Any = None
        self._pubsub: Any = None
        self._listen_task: asyncio.Task[None] | None = None

    def subscribe(self, handler: MessageHandler) -> None:
        self._handlers.append(handler)

    async def start(self) -> None:
        import redis.asyncio as aioredis

        self._redis = aioredis.from_url(self.redis_url, decode_responses=True)
        await self._redis.ping()
        self._pubsub = self._redis.pubsub()
        await self._pubsub.subscribe(self.stream_name)
        self._listen_task = asyncio.create_task(self._listen_loop())

    async def _listen_loop(self) -> None:
        assert self._pubsub is not None
        try:
            async for raw in self._pubsub.listen():
                if raw.get("type") != "message":
                    continue
                data = json.loads(raw["data"])
                for handler in list(self._handlers):
                    try:
                        await handler(data)
                    except Exception:
                        logger.exception("Redis subscriber handler error")
        except asyncio.CancelledError:
            return

    async def stop(self) -> None:
        if self._listen_task:
            self._listen_task.cancel()
            try:
                await self._listen_task
            except asyncio.CancelledError:
                pass
        if self._pubsub:
            await self._pubsub.close()
        if self._redis:
            await self._redis.close()

    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        assert self._redis is not None
        encoded = json.dumps(message, default=str)
        await self._redis.xadd(
            self.stream_name,
            {"channel": channel, "payload": encoded},
            maxlen=5000,
            approximate=True,
        )
        await self._redis.publish(self.stream_name, encoded)

    async def set_hot_snapshot(self, key: str, payload: dict[str, Any]) -> None:
        assert self._redis is not None
        await self._redis.set(f"ipl2027:{key}", json.dumps(payload, default=str), ex=3600)

    async def get_hot_snapshot(self, key: str) -> dict[str, Any] | None:
        assert self._redis is not None
        raw = await self._redis.get(f"ipl2027:{key}")
        return json.loads(raw) if raw else None


async def create_event_bus(redis_url: str | None) -> EventBus:
    """Connect to Redis if configured & reachable, otherwise fall back cleanly."""
    if redis_url:
        try:
            bus = RedisEventBus(redis_url)
            await bus.start()
            logger.info("Connected to RedisEventBus at %s", redis_url)
            return bus
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to InMemoryEventBus", exc)
    bus = InMemoryEventBus()
    await bus.start()
    return bus
