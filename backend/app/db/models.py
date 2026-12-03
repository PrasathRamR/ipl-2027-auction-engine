from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class AuctionConfigModel(Base):
    __tablename__ = "auction_config"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    season_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    purse_cap_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    min_squad_size: Mapped[int] = mapped_column(Integer, nullable=False)
    max_squad_size: Mapped[int] = mapped_column(Integer, nullable=False)
    max_overseas: Mapped[int] = mapped_column(Integer, nullable=False)
    min_base_price_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    rtm_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    bid_increment_slabs: Mapped[list] = mapped_column(JSON, nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False)


class FranchiseModel(Base):
    __tablename__ = "franchises"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    primary_color: Mapped[str] = mapped_column(String(16), nullable=False, default="#3B82F6")
    home_venue: Mapped[str] = mapped_column(String(128), nullable=False)
    retained_spend_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    initial_remaining_purse_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    remaining_purse_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    retained_indian_count: Mapped[int] = mapped_column(Integer, nullable=False)
    retained_overseas_count: Mapped[int] = mapped_column(Integer, nullable=False)
    squad_count: Mapped[int] = mapped_column(Integer, nullable=False)
    overseas_count: Mapped[int] = mapped_column(Integer, nullable=False)
    venue_profile_weights: Mapped[dict] = mapped_column(JSON, nullable=False)
    retained_archetype_coverage: Mapped[dict] = mapped_column(JSON, nullable=False)


class AuctionSetModel(Base):
    __tablename__ = "auction_sets"

    set_number: Mapped[int] = mapped_column(Integer, primary_key=True)
    set_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    is_accelerated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PlayerModel(Base):
    __tablename__ = "players"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    lot_number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    set_number: Mapped[int] = mapped_column(Integer, ForeignKey("auction_sets.set_number"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    nationality: Mapped[str] = mapped_column(String(64), nullable=False)
    is_overseas: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    is_capped: Mapped[bool] = mapped_column(Boolean, nullable=False)
    primary_role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    tactical_archetypes: Mapped[dict] = mapped_column(JSON, nullable=False)
    base_price_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    auction_status: Mapped[str] = mapped_column(String(32), nullable=False, default="UPCOMING", index=True)

    metrics: Mapped[PlayerMetricsModel] = relationship(
        back_populates="player",
        uselist=False,
        cascade="all, delete-orphan",
    )


class PlayerMetricsModel(Base):
    __tablename__ = "player_metrics"

    player_id: Mapped[str] = mapped_column(String(36), ForeignKey("players.id"), primary_key=True)
    vorp_overall: Mapped[float] = mapped_column(Float, nullable=False)
    pp_impact: Mapped[float] = mapped_column(Float, nullable=False)
    mid_impact: Mapped[float] = mapped_column(Float, nullable=False)
    death_impact: Mapped[float] = mapped_column(Float, nullable=False)
    availability_factor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    intrinsic_value_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_t20_features: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    player: Mapped[PlayerModel] = relationship(back_populates="metrics")


class SquadRosterModel(Base):
    __tablename__ = "squad_rosters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    franchise_code: Mapped[str] = mapped_column(String(16), ForeignKey("franchises.code"), nullable=False, index=True)
    player_id: Mapped[str] = mapped_column(String(36), ForeignKey("players.id"), unique=True, nullable=False)
    acquisition_type: Mapped[str] = mapped_column(String(32), nullable=False, default="AUCTION")
    price_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    acquired_seq_id: Mapped[int] = mapped_column(Integer, nullable=False)


class AuctionEventModel(Base):
    __tablename__ = "auction_events"
    __table_args__ = (
        Index("ix_auction_events_player_seq", "player_id", "seq_id"),
    )

    seq_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    player_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("players.id"), nullable=True)
    franchise_code: Mapped[str | None] = mapped_column(String(16), ForeignKey("franchises.code"), nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    source_priority: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_name: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    supersedes_event_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    is_voided: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ValuationSnapshotModel(Base):
    __tablename__ = "valuation_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    seq_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    player_id: Mapped[str] = mapped_column(String(36), ForeignKey("players.id"), nullable=False)
    target_franchise_code: Mapped[str] = mapped_column(String(16), ForeignKey("franchises.code"), nullable=False)
    current_bid_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    fair_value_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    max_bid_ceiling_lakhs: Mapped[int] = mapped_column(Integer, nullable=False)
    scarcity_multiplier: Mapped[float] = mapped_column(Float, nullable=False)
    rival_threat_scores: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    fallback_targets: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
