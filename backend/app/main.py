from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.analytics.engine import WarRoomAnalyticsEngine
from app.api.routes import router
from app.config import Settings, get_settings
from app.db.session import DatabaseManager
from app.ingestion.adapters import (
    ExternalWebhookPollingAdapter,
    OperatorConsoleAdapter,
    ReplaySimulatorAdapter,
)
from app.ingestion.service import AuctionIngestionService
from app.streaming.event_bus import EventBus, create_event_bus
from app.streaming.ws_hub import WebSocketHub

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


@dataclass
class AppContext:
    settings: Settings
    db_manager: DatabaseManager
    event_bus: EventBus
    ws_hub: WebSocketHub
    analytics: WarRoomAnalyticsEngine
    ingestion: AuctionIngestionService
    operator: OperatorConsoleAdapter
    replay: ReplaySimulatorAdapter
    external: ExternalWebhookPollingAdapter


def create_app(
    database_url: str | None = None,
    redis_url: str | None = None,
    data_dir: Path | None = None,
) -> FastAPI:
    base_settings = get_settings()
    resolved_db = database_url or base_settings.database_url
    resolved_redis = redis_url if redis_url is not None else base_settings.redis_url
    resolved_data_dir = data_dir or base_settings.data_path

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db_manager = DatabaseManager(resolved_db)
        event_bus = await create_event_bus(resolved_redis)
        ws_hub = WebSocketHub()
        analytics = WarRoomAnalyticsEngine()
        ingestion = AuctionIngestionService(
            db_manager=db_manager,
            event_bus=event_bus,
            ws_hub=ws_hub,
            analytics=analytics,
            data_dir=resolved_data_dir,
            default_franchise=base_settings.default_war_room_franchise,
        )
        ingestion.bootstrap(auto_seed=base_settings.auto_seed)

        operator = OperatorConsoleAdapter(ingestion)
        replay = ReplaySimulatorAdapter(ingestion)
        external = ExternalWebhookPollingAdapter(ingestion)
        await operator.start()

        app.state.ctx = AppContext(
            settings=base_settings,
            db_manager=db_manager,
            event_bus=event_bus,
            ws_hub=ws_hub,
            analytics=analytics,
            ingestion=ingestion,
            operator=operator,
            replay=replay,
            external=external,
        )
        try:
            yield
        finally:
            await replay.stop()
            await external.stop()
            await event_bus.stop()

    app = FastAPI(
        title="IPL 2027 Auction Analytics Engine",
        version="0.1.0",
        description="Event-sourced live feed-in data model & MILP war-room analytics for IPL 2027 Mini-Auction.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=base_settings.cors_origin_list + ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()
