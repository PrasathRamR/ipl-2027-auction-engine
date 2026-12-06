from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.domain.enums import AuctionStatus
from app.main import create_app

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def test_hybrid_priority_deduplication_and_websocket(tmp_path: Path):
    app = create_app(
        database_url=f"sqlite:///{tmp_path / 'api_test.db'}",
        redis_url="",
        data_dir=DATA_DIR,
    )
    with TestClient(app) as client:
        # 1. Verify built-in War-Room UI and exact IPL 2027 seed dimensions
        ui_resp = client.get("/")
        assert ui_resp.status_code == 200
        assert "IPL 2027 Auction War-Room Engine" in ui_resp.text

        health = client.get("/api/health").json()
        assert health["status"] == "ok"

        players = client.get("/api/players").json()
        assert len(players) == 282
        assert sum(1 for p in players if not p["is_overseas"]) == 208
        assert sum(1 for p in players if p["is_overseas"]) == 74

        state0 = client.get("/api/state?franchise=RCB").json()
        assert state0["auction_summary"]["total_remaining_purse_lakhs"] == 29560
        assert state0["scarcity"]["total_open_slots"] == 66
        assert state0["scarcity"]["total_open_overseas_slots"] == 25

        mi = next(f for f in state0["franchises"] if f["code"] == "MI")
        assert mi["remaining_purse_lakhs"] == 3025
        assert mi["squad_count"] == 16
        assert mi["overseas_count"] == 6

        csk_squad = client.get("/api/franchises/CSK/squad").json()
        assert len(csk_squad["retained_players"]) == 19
        assert any(p["full_name"] == "Ruturaj Gaikwad" for p in csk_squad["retained_players"])

        # 2. Connect WebSocket & receive initial_sync (+ initial presence_update)
        with client.websocket_connect("/ws/auction?franchise=RCB&since_seq=0&user_name=Prasath") as ws:
            init_msg = ws.receive_json()
            assert init_msg["type"] == "initial_sync"
            assert init_msg["state"]["target_franchise_code"] == "RCB"
            pres_msg = ws.receive_json()
            assert pres_msg["type"] == "presence_update"
            assert pres_msg["online_users"][0]["user_name"] == "Prasath"

            # 3. Open lot #1 via Operator Console (priority 100)
            r_open = client.post(
                "/api/operator/lot/open",
                json={"lot_number": 1},
                headers={"X-User-Name": "Prasath"},
            )
            assert r_open.status_code == 200
            ws_open = ws.receive_json()
            assert ws_open["type"] == "war_room_update"
            assert ws_open["event"]["actor_name"] == "Prasath"
            assert ws_open["state"]["active_lot"]["lot_number"] == 1
            assert ws_open["state"]["active_valuation"] is not None

            lot1 = ws_open["state"]["active_lot"]
            base = lot1["base_price_lakhs"]

            # 4. Operator places opening bid for CSK
            r_bid = client.post(
                "/api/operator/bid",
                json={"franchise_code": "CSK", "bid_amount_lakhs": base},
                headers={"X-User-Name": "Prasath"},
            )
            assert r_bid.status_code == 200
            ws_bid = ws.receive_json()
            assert ws_bid["state"]["active_lot"]["leading_franchise"] == "CSK"

            # 5. Late lower-priority external webhook replays the exact same bid -> DEDUPLICATED
            r_dup = client.post(
                "/api/feeds/webhook",
                json={
                    "event_type": "BID_PLACED",
                    "lot_number": 1,
                    "franchise_code": "CSK",
                    "bid_amount_lakhs": base,
                },
            )
            assert r_dup.status_code == 200
            assert r_dup.json()["status"] == "DEDUPLICATED_BY_PRIORITY"

            # 6. Switch war-room franchise live over WebSocket
            ws.send_json({"action": "switch_franchise", "franchise_code": "MI"})
            ws_sw = ws.receive_json()
            assert ws_sw["type"] == "franchise_switched"
            assert ws_sw["state"]["target_franchise_code"] == "MI"
            assert ws_sw["state"]["active_valuation"]["target_franchise_code"] == "MI"
            pres_sw = ws.receive_json()
            assert pres_sw["type"] == "presence_update"

            # 7. Sell lot #1 and then void the sale via Operator Undo
            r_sell = client.post("/api/operator/lot/sell", json={}, headers={"X-User-Name": "Prasath"})
            assert r_sell.status_code == 200
            sold_ev_id = r_sell.json()["event"]["event_id"]
            ws_sold = ws.receive_json()
            assert ws_sold["state"]["active_lot"] is None
            assert ws_sold["state"]["auction_summary"]["sold_count"] == 1

            r_void = client.post(
                f"/api/operator/events/{sold_ev_id}/void",
                json={"reason": "Undo test"},
                headers={"X-User-Name": "Prasath"},
            )
            assert r_void.status_code == 200
            ws_resync = ws.receive_json()
            assert ws_resync["type"] == "state_resync"
            assert ws_resync["state"]["auction_summary"]["sold_count"] == 0
            assert ws_resync["state"]["active_lot"]["lot_number"] == 1


def test_multiplayer_single_pool_sync_and_user_attribution(tmp_path: Path):
    """Two teammates edit the same shared auction pool with live sync & attribution."""
    app = create_app(
        database_url=f"sqlite:///{tmp_path / 'multiplayer.db'}",
        redis_url="",
        data_dir=DATA_DIR,
    )
    with TestClient(app) as client:
        with (
            client.websocket_connect("/ws/auction?franchise=RCB&user_name=Prasath") as ws_a,
            client.websocket_connect("/ws/auction?franchise=MI&user_name=Arjun") as ws_b,
        ):
            # Drain initial sync & join presence frames
            assert ws_a.receive_json()["type"] == "initial_sync"
            assert ws_a.receive_json()["type"] == "presence_update"  # Prasath joined
            assert ws_b.receive_json()["type"] == "initial_sync"
            pres_a = ws_a.receive_json()  # Arjun joined
            pres_b = ws_b.receive_json()
            assert {u["user_name"] for u in pres_a["online_users"]} == {"Prasath", "Arjun"}
            assert {u["user_name"] for u in pres_b["online_users"]} == {"Prasath", "Arjun"}

            # Prasath opens Lot #1 -> both Prasath (RCB view) and Arjun (MI view) get live update
            r_open = client.post(
                "/api/operator/lot/open",
                json={"lot_number": 1},
                headers={"X-User-Name": "Prasath"},
            )
            assert r_open.status_code == 200
            upd_a = ws_a.receive_json()
            upd_b = ws_b.receive_json()
            assert upd_a["event"]["actor_name"] == "Prasath"
            assert upd_b["event"]["actor_name"] == "Prasath"
            assert upd_a["state"]["target_franchise_code"] == "RCB"
            assert upd_b["state"]["target_franchise_code"] == "MI"

            base = upd_a["state"]["active_lot"]["base_price_lakhs"]

            # Arjun places a bid -> Prasath sees Arjun's attribution immediately
            r_bid = client.post(
                "/api/operator/bid",
                json={"franchise_code": "MI", "bid_amount_lakhs": base},
                headers={"X-User-Name": "Arjun"},
            )
            assert r_bid.status_code == 200
            bid_a = ws_a.receive_json()
            bid_b = ws_b.receive_json()
            assert bid_a["event"]["actor_name"] == "Arjun"
            assert bid_b["event"]["actor_name"] == "Arjun"
            assert bid_a["state"]["user_contributions"] == {"Prasath": 1, "Arjun": 1}

            # Verify per-user filtered audit API
            arjun_events = client.get("/api/events?actor_name=Arjun").json()
            assert len(arjun_events) == 1
            assert arjun_events[0]["event_type"] == "BID_PLACED"
            assert arjun_events[0]["actor_name"] == "Arjun"


def test_full_282_player_mini_auction_dry_run_invariants(tmp_path: Path):
    """Run a complete 282-player simulated mini-auction verifying all IPL 2027 invariants."""
    app = create_app(
        database_url=f"sqlite:///{tmp_path / 'dry_run.db'}",
        redis_url="",
        data_dir=DATA_DIR,
    )
    with TestClient(app):
        ctx = app.state.ctx
        import asyncio

        async def run_sim():
            steps = 0
            while steps < 5000:
                rec = await ctx.replay.step_once(broadcast=False)
                if rec is None:
                    break
                steps += 1
            return steps

        total_events = asyncio.run(run_sim())
        assert total_events > 282

        state = ctx.ingestion.state
        assert state is not None

        # Verify strict IPL 2027 invariants across all 10 franchises
        for f in state.franchises.values():
            assert f.remaining_purse_lakhs >= 0, f"{f.code} went negative purse"
            assert f.squad_count <= state.config.max_squad_size, f"{f.code} exceeded 25 squad cap"
            assert f.overseas_count <= state.config.max_overseas, f"{f.code} exceeded 8 OS cap"

        sold_players = [
            p for p in state.players.values() if p.auction_status == AuctionStatus.SOLD
        ]
        assert len(sold_players) > 0
        assert len(sold_players) <= 66
        # Conservation of purse: initial 29560L == remaining + total_sold_spend
        rem_purse = sum(f.remaining_purse_lakhs for f in state.franchises.values())
        total_spend = sum(p.sold_price_lakhs or 0 for p in sold_players)
        assert rem_purse + total_spend == 29560
