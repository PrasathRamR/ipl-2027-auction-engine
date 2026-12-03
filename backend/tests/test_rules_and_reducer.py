from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from app.config import load_auction_config
from app.db.session import DatabaseManager
from app.domain.enums import AuctionStatus, EventType, FeedSource
from app.domain.reducer import rebuild_state_from_events
from app.domain.rules import RuleViolationError, max_legal_bid, next_bid_increment
from app.domain.schemas import AuctionEventDraft, AuctionEventRecord, utc_now
from app.ingestion.seeder import load_initial_auction_state, seed_database

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _make_seeded_state(tmp_path: Path):
    dbm = DatabaseManager(f"sqlite:///{tmp_path / 'test_rules.db'}")
    dbm.create_tables()
    with dbm.session() as db:
        seed_database(db, DATA_DIR, force_reset=True)
        return load_initial_auction_state(db)


def test_bid_increment_slabs():
    cfg = load_auction_config(DATA_DIR)
    assert next_bid_increment(30, cfg) == 5
    assert next_bid_increment(95, cfg) == 5
    assert next_bid_increment(100, cfg) == 10
    assert next_bid_increment(190, cfg) == 10
    assert next_bid_increment(200, cfg) == 20
    assert next_bid_increment(480, cfg) == 20
    assert next_bid_increment(500, cfg) == 25
    assert next_bid_increment(1500, cfg) == 25


def test_max_legal_bid_enforces_min_squad_reserve_and_caps():
    cfg = load_auction_config(DATA_DIR)
    # 17 players in squad (needs 1 more to reach min 18) -> 0 remaining min slots AFTER this buy
    assert max_legal_bid(1000, 17, 5, False, cfg) == 1000
    # 15 players in squad -> after buying 1, still needs 2 more at 30L = 60L reserve
    assert max_legal_bid(1000, 15, 5, False, cfg) == 940
    # Overseas cap hit (8/8) -> 0 for overseas, full legal for Indian
    assert max_legal_bid(1000, 18, 8, True, cfg) == 0
    assert max_legal_bid(1000, 18, 8, False, cfg) == 1000
    # Squad full (25/25) -> 0 for everyone
    assert max_legal_bid(1000, 25, 6, False, cfg) == 0


def test_rules_reject_self_outbid_and_over_purse(tmp_path: Path):
    state = _make_seeded_state(tmp_path)
    first_player = sorted(state.players.values(), key=lambda p: p.lot_number)[0]

    ev1 = AuctionEventRecord(
        seq_id=1,
        event_id=uuid4(),
        event_type=EventType.LOT_OPENED,
        source=FeedSource.OPERATOR_CONSOLE,
        source_priority=100,
        occurred_at=utc_now(),
        ingested_at=utc_now(),
        player_id=first_player.id,
        payload={"round_type": "REGULAR"},
    )
    state.apply_record(ev1)

    ev2 = AuctionEventRecord(
        seq_id=2,
        event_id=uuid4(),
        event_type=EventType.BID_PLACED,
        source=FeedSource.OPERATOR_CONSOLE,
        source_priority=100,
        occurred_at=utc_now(),
        ingested_at=utc_now(),
        player_id=first_player.id,
        franchise_code="RCB",
        payload={"bid_amount_lakhs": first_player.base_price_lakhs},
    )
    state.apply_record(ev2)

    # RCB cannot outbid itself
    with pytest.raises(RuleViolationError, match="already holds"):
        state.validate_draft(
            AuctionEventDraft(
                event_type=EventType.BID_PLACED,
                player_id=first_player.id,
                franchise_code="RCB",
                payload={"bid_amount_lakhs": first_player.base_price_lakhs + 25},
            )
        )

    # MI cannot exceed its remaining purse
    with pytest.raises(RuleViolationError, match="exceeds Max Legal Bid"):
        state.validate_draft(
            AuctionEventDraft(
                event_type=EventType.BID_PLACED,
                player_id=first_player.id,
                franchise_code="MI",
                payload={"bid_amount_lakhs": 5000},
            )
        )


def test_deterministic_replay_and_void_rollback(tmp_path: Path):
    initial = _make_seeded_state(tmp_path)
    p1 = sorted(initial.players.values(), key=lambda p: p.lot_number)[0]
    rcb_start_purse = initial.franchises["RCB"].remaining_purse_lakhs
    rcb_start_squad = initial.franchises["RCB"].squad_count

    e_open = AuctionEventRecord(
        seq_id=1,
        event_id=uuid4(),
        event_type=EventType.LOT_OPENED,
        source=FeedSource.OPERATOR_CONSOLE,
        source_priority=100,
        occurred_at=utc_now(),
        ingested_at=utc_now(),
        player_id=p1.id,
        payload={},
    )
    e_bid1 = AuctionEventRecord(
        seq_id=2,
        event_id=uuid4(),
        event_type=EventType.BID_PLACED,
        source=FeedSource.OPERATOR_CONSOLE,
        source_priority=100,
        occurred_at=utc_now(),
        ingested_at=utc_now(),
        player_id=p1.id,
        franchise_code="RCB",
        payload={"bid_amount_lakhs": 200},
    )
    e_sold = AuctionEventRecord(
        seq_id=3,
        event_id=uuid4(),
        event_type=EventType.PLAYER_SOLD,
        source=FeedSource.OPERATOR_CONSOLE,
        source_priority=100,
        occurred_at=utc_now(),
        ingested_at=utc_now(),
        player_id=p1.id,
        franchise_code="RCB",
        payload={"sold_price_lakhs": 200},
    )

    s_a = rebuild_state_from_events(initial, [e_open, e_bid1, e_sold])
    s_b = rebuild_state_from_events(initial, [e_open, e_bid1, e_sold])

    assert s_a.franchises["RCB"].remaining_purse_lakhs == rcb_start_purse - 200
    assert s_a.franchises["RCB"].squad_count == rcb_start_squad + 1
    assert s_a.players[str(p1.id)].auction_status == AuctionStatus.SOLD
    # Byte-equivalent deterministic replay
    assert s_a.franchises["RCB"].to_view(s_a.config) == s_b.franchises["RCB"].to_view(s_b.config)

    # Voiding the sale restores purse, squad count, and re-opens the active lot cleanly
    e_void = AuctionEventRecord(
        seq_id=4,
        event_id=uuid4(),
        event_type=EventType.EVENT_VOIDED,
        source=FeedSource.OPERATOR_CONSOLE,
        source_priority=100,
        occurred_at=utc_now(),
        ingested_at=utc_now(),
        supersedes_event_id=e_sold.event_id,
        payload={"reason": "Misheard hammer"},
    )
    s_rolled = rebuild_state_from_events(initial, [e_open, e_bid1, e_sold, e_void])
    assert s_rolled.franchises["RCB"].remaining_purse_lakhs == rcb_start_purse
    assert s_rolled.franchises["RCB"].squad_count == rcb_start_squad
    assert s_rolled.active_lot is not None
    assert s_rolled.active_lot.leading_franchise == "RCB"
    assert s_rolled.players[str(p1.id)].auction_status == AuctionStatus.ON_HAMMER
