from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.domain.enums import (
    SOURCE_PRIORITY,
    AuctionStatus,
    BidHeat,
    EventType,
    FeedHealthStatus,
    FeedSource,
    RecommendationAction,
    ThreatLevel,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuctionEventDraft(BaseModel):
    event_id: UUID = Field(default_factory=uuid4)
    event_type: EventType
    source: FeedSource = FeedSource.OPERATOR_CONSOLE
    source_priority: int | None = None
    actor_name: str | None = None
    occurred_at: datetime = Field(default_factory=utc_now)
    player_id: UUID | None = None
    franchise_code: str | None = None
    supersedes_event_id: UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)

    def resolved_priority(self) -> int:
        if self.source_priority is not None:
            return self.source_priority
        return SOURCE_PRIORITY.get(self.source, 50)


class AuctionEventRecord(BaseModel):
    seq_id: int
    event_id: UUID
    event_type: EventType
    source: FeedSource
    source_priority: int
    actor_name: str | None = None
    occurred_at: datetime
    ingested_at: datetime
    player_id: UUID | None = None
    franchise_code: str | None = None
    supersedes_event_id: UUID | None = None
    is_voided: bool = False
    payload: dict[str, Any] = Field(default_factory=dict)


class OnlineUserView(BaseModel):
    client_id: str
    user_name: str
    war_room_franchise: str
    connected_at: datetime
    actions_count: int = 0


class PlayerMetricsView(BaseModel):
    vorp_overall: float
    pp_impact: float
    mid_impact: float
    death_impact: float
    availability_factor: float
    intrinsic_value_lakhs: int


class PlayerView(BaseModel):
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
    auction_status: AuctionStatus
    sold_to_franchise: str | None = None
    sold_price_lakhs: int | None = None
    metrics: PlayerMetricsView


class RetainedPlayerView(BaseModel):
    full_name: str
    nationality: str
    is_overseas: bool
    primary_role: str
    acquisition_type: str = "RETAINED"
    is_captain: bool = False
    vorp_overall: float
    tactical_archetypes: dict[str, float] = Field(default_factory=dict)


class FranchiseStateView(BaseModel):
    code: str
    name: str
    primary_color: str
    home_venue: str
    retained_spend_lakhs: int
    remaining_purse_lakhs: int
    squad_count: int
    indian_count: int
    overseas_count: int
    open_slots: int
    open_overseas_slots: int
    max_legal_bid_indian_lakhs: int
    max_legal_bid_overseas_lakhs: int
    venue_profile_weights: dict[str, float]
    archetype_coverage: dict[str, float]
    archetype_gap_urgency: dict[str, float] = Field(default_factory=dict)
    retained_players: list[RetainedPlayerView] = Field(default_factory=list)
    acquired_player_ids: list[UUID] = Field(default_factory=list)


class ActiveLotView(BaseModel):
    player_id: UUID
    lot_number: int
    player_name: str
    primary_role: str
    is_overseas: bool
    base_price_lakhs: int
    current_bid_lakhs: int
    leading_franchise: str | None = None
    next_min_bid_lakhs: int
    bid_count: int = 0
    round_type: str = "REGULAR"
    recent_bids: list[dict[str, Any]] = Field(default_factory=list)


class RivalThreat(BaseModel):
    franchise_code: str
    franchise_name: str
    threat_level: ThreatLevel
    bid_probability: float
    estimated_ceiling_lakhs: int
    remaining_purse_lakhs: int
    max_legal_bid_lakhs: int
    marginal_gain: float
    reason: str


class FallbackTarget(BaseModel):
    player_id: UUID
    lot_number: int
    full_name: str
    nationality: str
    is_overseas: bool
    primary_role: str
    expected_price_lakhs: int
    projected_savings_lakhs: int
    similarity_score: float
    vorp_overall: float


class ValuationSnapshotView(BaseModel):
    seq_id: int
    player_id: UUID
    target_franchise_code: str
    current_bid_lakhs: int
    next_bid_lakhs: int
    intrinsic_value_lakhs: int
    fair_value_lakhs: int
    max_bid_ceiling_lakhs: int
    max_legal_bid_lakhs: int
    scarcity_multiplier: float
    marginal_squad_gain: float
    opportunity_cost_lakhs: int
    bid_heat: BidHeat
    recommendation: RecommendationAction
    recommendation_rationale: str
    solve_time_ms: float
    rival_threats: list[RivalThreat] = Field(default_factory=list)
    fallback_targets: list[FallbackTarget] = Field(default_factory=list)


class ArchetypeScarcityItem(BaseModel):
    archetype: str
    remaining_total: int
    remaining_indian: int
    remaining_overseas: int
    quality_supply: float
    demand_pressure: float
    scarcity_index: float
    inflation_multiplier: float
    neediest_franchises: list[str] = Field(default_factory=list)


class ScarcityRadarView(BaseModel):
    seq_id: int
    liquidity_ratio: float
    total_remaining_purse_lakhs: int
    total_open_slots: int
    total_open_overseas_slots: int
    remaining_players: int
    archetypes: list[ArchetypeScarcityItem]


class FeedHealthItem(BaseModel):
    adapter_name: str
    source: FeedSource
    priority: int
    status: FeedHealthStatus
    last_event_at: datetime | None = None
    events_ingested: int = 0
    errors: int = 0


class WarRoomStateResponse(BaseModel):
    seq_id: int
    target_franchise_code: str
    active_lot: ActiveLotView | None
    active_valuation: ValuationSnapshotView | None
    franchises: list[FranchiseStateView]
    scarcity: ScarcityRadarView
    recent_events: list[AuctionEventRecord]
    feed_health: list[FeedHealthItem]
    online_users: list[OnlineUserView] = Field(default_factory=list)
    user_contributions: dict[str, int] = Field(default_factory=dict)
    auction_summary: dict[str, Any]
