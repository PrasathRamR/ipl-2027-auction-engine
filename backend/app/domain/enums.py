from __future__ import annotations

from enum import Enum


class EventType(str, Enum):
    LOT_OPENED = "LOT_OPENED"
    BID_PLACED = "BID_PLACED"
    PLAYER_SOLD = "PLAYER_SOLD"
    PLAYER_UNSOLD = "PLAYER_UNSOLD"
    LOT_RECALLED_ACCELERATED = "LOT_RECALLED_ACCELERATED"
    EVENT_VOIDED = "EVENT_VOIDED"
    EVENT_CORRECTED = "EVENT_CORRECTED"


class AuctionStatus(str, Enum):
    UPCOMING = "UPCOMING"
    ON_HAMMER = "ON_HAMMER"
    SOLD = "SOLD"
    UNSOLD = "UNSOLD"
    RECALLED = "RECALLED"


class FeedSource(str, Enum):
    OPERATOR_CONSOLE = "operator_console"
    REPLAY_SIMULATOR = "replay_simulator"
    EXTERNAL_API = "external_api"
    EXTERNAL_WEBHOOK = "external_webhook"


SOURCE_PRIORITY: dict[FeedSource, int] = {
    FeedSource.OPERATOR_CONSOLE: 100,
    FeedSource.REPLAY_SIMULATOR: 80,
    FeedSource.EXTERNAL_API: 60,
    FeedSource.EXTERNAL_WEBHOOK: 50,
}


class TacticalArchetype(str, Enum):
    PP_OPENER = "PP_OPENER"
    ANCHOR_TOP = "ANCHOR_TOP"
    SPIN_BASHER_MID = "SPIN_BASHER_MID"
    FINISHER = "FINISHER"
    WK_BATTER = "WK_BATTER"
    PACE_AR = "PACE_AR"
    SPIN_AR = "SPIN_AR"
    PP_PACER = "PP_PACER"
    DEATH_PACER = "DEATH_PACER"
    QUALITY_SPINNER = "QUALITY_SPINNER"


class BidHeat(str, Enum):
    STEAL = "STEAL"
    UNDERVALUED = "UNDERVALUED"
    FAIR = "FAIR"
    STRETCH = "STRETCH"
    OVERPAY = "OVERPAY"


class RecommendationAction(str, Enum):
    STRONG_BUY = "STRONG_BUY"
    BID = "BID"
    CAUTION = "CAUTION"
    WALK_AWAY = "WALK_AWAY"
    INELIGIBLE = "INELIGIBLE"


class ThreatLevel(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    OUT = "OUT"


class FeedHealthStatus(str, Enum):
    LIVE = "LIVE"
    DEGRADED = "DEGRADED"
    IDLE = "IDLE"
    OFFLINE = "OFFLINE"
