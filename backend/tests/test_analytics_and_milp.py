from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from app.analytics.engine import WarRoomAnalyticsEngine
from app.analytics.gap_analyzer import marginal_squad_gain
from app.analytics.valuation import compute_scarcity_radar
from app.db.session import DatabaseManager
from app.domain.enums import AuctionStatus, EventType, FeedSource
from app.domain.schemas import AuctionEventRecord, utc_now
from app.ingestion.seeder import load_initial_auction_state, seed_database

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _make_seeded_state(tmp_path: Path):
    dbm = DatabaseManager(f"sqlite:///{tmp_path / 'test_analytics.db'}")
    dbm.create_tables()
    with dbm.session() as db:
        seed_database(db, DATA_DIR, force_reset=True)
        return load_initial_auction_state(db)


def test_diminishing_returns_when_role_is_filled(tmp_path: Path):
    state = _make_seeded_state(tmp_path)
    rcb = state.franchises["RCB"]
    death_pacers = [
        p for p in state.players.values() if p.tactical_archetypes.get("DEATH_PACER", 0) >= 0.7
    ]
    assert death_pacers, "Expected at least one top death pacer in seed pool"
    target = death_pacers[0]

    gain_before = marginal_squad_gain(rcb, target, state.config)

    # Simulate RCB already having heavy DEATH_PACER coverage
    rcb_filled = deepcopy(rcb)
    rcb_filled.archetype_coverage["DEATH_PACER"] = 2.6
    gain_after = marginal_squad_gain(rcb_filled, target, state.config)

    assert gain_after < gain_before, "Filling an archetype must reduce marginal gain for redundant players"


def test_scarcity_inflation_rises_when_role_supply_depletes(tmp_path: Path):
    state = _make_seeded_state(tmp_path)
    radar_before = compute_scarcity_radar(state)
    before_item = next(a for a in radar_before.archetypes if a.archetype == "DEATH_PACER")

    # Mark top 12 DEATH_PACER players as SOLD/UNSOLD to drain supply
    dp_players = sorted(
        (p for p in state.players.values() if p.tactical_archetypes.get("DEATH_PACER", 0) >= 0.4),
        key=lambda p: p.metrics.vorp_overall,
        reverse=True,
    )
    for p in dp_players[:12]:
        p.auction_status = AuctionStatus.UNSOLD

    radar_after = compute_scarcity_radar(state)
    after_item = next(a for a in radar_after.archetypes if a.archetype == "DEATH_PACER")

    assert after_item.quality_supply < before_item.quality_supply
    assert after_item.scarcity_index > before_item.scarcity_index
    assert after_item.inflation_multiplier >= before_item.inflation_multiplier


def test_milp_max_bid_ceiling_latency_and_outputs(tmp_path: Path):
    state = _make_seeded_state(tmp_path)
    engine = WarRoomAnalyticsEngine()

    marquee = sorted(state.players.values(), key=lambda p: p.lot_number)[0]
    state.apply_record(
        AuctionEventRecord(
            seq_id=1,
            event_id=uuid4(),
            event_type=EventType.LOT_OPENED,
            source=FeedSource.OPERATOR_CONSOLE,
            source_priority=100,
            occurred_at=utc_now(),
            ingested_at=utc_now(),
            player_id=marquee.id,
            payload={},
        )
    )

    snap = engine.get_active_valuation(state, "RCB")
    assert snap is not None
    assert snap.fair_value_lakhs >= marquee.base_price_lakhs
    assert 0 <= snap.max_bid_ceiling_lakhs <= snap.max_legal_bid_lakhs
    assert len(snap.rival_threats) == 9
    assert len(snap.fallback_targets) > 0
    # Verify real-time war-room latency budget (< 250 ms; typically < 40 ms)
    assert snap.solve_time_ms < 250.0, f"MILP solve took too long: {snap.solve_time_ms} ms"
