"""Initial IPL 2027 auction schema.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-03
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auction_config",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("season_code", sa.String(64), nullable=False, unique=True),
        sa.Column("purse_cap_lakhs", sa.Integer(), nullable=False),
        sa.Column("min_squad_size", sa.Integer(), nullable=False),
        sa.Column("max_squad_size", sa.Integer(), nullable=False),
        sa.Column("max_overseas", sa.Integer(), nullable=False),
        sa.Column("min_base_price_lakhs", sa.Integer(), nullable=False),
        sa.Column("rtm_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("bid_increment_slabs", sa.JSON(), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
    )
    op.create_table(
        "franchises",
        sa.Column("code", sa.String(16), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("primary_color", sa.String(16), nullable=False),
        sa.Column("home_venue", sa.String(128), nullable=False),
        sa.Column("retained_spend_lakhs", sa.Integer(), nullable=False),
        sa.Column("initial_remaining_purse_lakhs", sa.Integer(), nullable=False),
        sa.Column("remaining_purse_lakhs", sa.Integer(), nullable=False),
        sa.Column("retained_indian_count", sa.Integer(), nullable=False),
        sa.Column("retained_overseas_count", sa.Integer(), nullable=False),
        sa.Column("squad_count", sa.Integer(), nullable=False),
        sa.Column("overseas_count", sa.Integer(), nullable=False),
        sa.Column("venue_profile_weights", sa.JSON(), nullable=False),
        sa.Column("retained_archetype_coverage", sa.JSON(), nullable=False),
    )
    op.create_table(
        "auction_sets",
        sa.Column("set_number", sa.Integer(), primary_key=True),
        sa.Column("set_code", sa.String(32), nullable=False, unique=True),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("is_accelerated", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_table(
        "players",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("lot_number", sa.Integer(), nullable=False, unique=True),
        sa.Column("set_number", sa.Integer(), sa.ForeignKey("auction_sets.set_number"), nullable=False),
        sa.Column("full_name", sa.String(128), nullable=False),
        sa.Column("nationality", sa.String(64), nullable=False),
        sa.Column("is_overseas", sa.Boolean(), nullable=False),
        sa.Column("is_capped", sa.Boolean(), nullable=False),
        sa.Column("primary_role", sa.String(32), nullable=False),
        sa.Column("tactical_archetypes", sa.JSON(), nullable=False),
        sa.Column("base_price_lakhs", sa.Integer(), nullable=False),
        sa.Column("auction_status", sa.String(32), nullable=False),
    )
    op.create_table(
        "player_metrics",
        sa.Column("player_id", sa.String(36), sa.ForeignKey("players.id"), primary_key=True),
        sa.Column("vorp_overall", sa.Float(), nullable=False),
        sa.Column("pp_impact", sa.Float(), nullable=False),
        sa.Column("mid_impact", sa.Float(), nullable=False),
        sa.Column("death_impact", sa.Float(), nullable=False),
        sa.Column("availability_factor", sa.Float(), nullable=False),
        sa.Column("intrinsic_value_lakhs", sa.Integer(), nullable=False),
        sa.Column("raw_t20_features", sa.JSON(), nullable=False),
    )
    op.create_table(
        "squad_rosters",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("franchise_code", sa.String(16), sa.ForeignKey("franchises.code"), nullable=False),
        sa.Column("player_id", sa.String(36), sa.ForeignKey("players.id"), nullable=False, unique=True),
        sa.Column("acquisition_type", sa.String(32), nullable=False),
        sa.Column("price_lakhs", sa.Integer(), nullable=False),
        sa.Column("acquired_seq_id", sa.Integer(), nullable=False),
    )
    op.create_table(
        "auction_events",
        sa.Column("seq_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(36), nullable=False, unique=True),
        sa.Column("event_type", sa.String(48), nullable=False),
        sa.Column("player_id", sa.String(36), sa.ForeignKey("players.id"), nullable=True),
        sa.Column("franchise_code", sa.String(16), sa.ForeignKey("franchises.code"), nullable=True),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("source_priority", sa.Integer(), nullable=False),
        sa.Column("actor_name", sa.String(64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("supersedes_event_id", sa.String(36), nullable=True),
        sa.Column("is_voided", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_table(
        "valuation_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("seq_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.String(36), sa.ForeignKey("players.id"), nullable=False),
        sa.Column("target_franchise_code", sa.String(16), sa.ForeignKey("franchises.code"), nullable=False),
        sa.Column("current_bid_lakhs", sa.Integer(), nullable=False),
        sa.Column("fair_value_lakhs", sa.Integer(), nullable=False),
        sa.Column("max_bid_ceiling_lakhs", sa.Integer(), nullable=False),
        sa.Column("scarcity_multiplier", sa.Float(), nullable=False),
        sa.Column("rival_threat_scores", sa.JSON(), nullable=False),
        sa.Column("fallback_targets", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    for table in [
        "valuation_snapshots",
        "auction_events",
        "squad_rosters",
        "player_metrics",
        "players",
        "auction_sets",
        "franchises",
        "auction_config",
    ]:
        op.drop_table(table)
