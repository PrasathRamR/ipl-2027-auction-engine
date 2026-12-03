from __future__ import annotations

import csv
import json
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import AuctionConfigData, load_auction_config
from app.db.models import (
    AuctionConfigModel,
    AuctionEventModel,
    AuctionSetModel,
    FranchiseModel,
    PlayerMetricsModel,
    PlayerModel,
    SquadRosterModel,
    ValuationSnapshotModel,
)
from app.domain.enums import AuctionStatus
from app.domain.reducer import AuctionState, FranchiseMutableState, PlayerMutableState
from app.domain.schemas import PlayerMetricsView, RetainedPlayerView


def deterministic_player_uuid(lot_number: int, full_name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"ipl2027:lot:{lot_number}:{full_name.strip().lower()}")


def seed_database(
    db: Session,
    data_dir: Path,
    force_reset: bool = False,
) -> AuctionConfigData:
    """Seed auction config, 10 franchises, sets, and 282-player shortlist into DB."""
    existing_players = db.scalar(select(PlayerModel.id).limit(1))
    if existing_players and not force_reset:
        cfg_row = db.scalar(select(AuctionConfigModel).limit(1))
        if cfg_row:
            return AuctionConfigData.model_validate(cfg_row.config_json)
        return load_auction_config(data_dir)

    if force_reset:
        for model in [
            ValuationSnapshotModel,
            SquadRosterModel,
            AuctionEventModel,
            PlayerMetricsModel,
            PlayerModel,
            AuctionSetModel,
            FranchiseModel,
            AuctionConfigModel,
        ]:
            db.execute(delete(model))
        db.commit()

    config = load_auction_config(data_dir)
    db.add(
        AuctionConfigModel(
            season_code=config.season_code,
            purse_cap_lakhs=config.purse_cap_lakhs,
            min_squad_size=config.min_squad_size,
            max_squad_size=config.max_squad_size,
            max_overseas=config.max_overseas,
            min_base_price_lakhs=config.min_base_price_lakhs,
            rtm_enabled=config.rtm_enabled,
            bid_increment_slabs=[s.model_dump() for s in config.bid_increment_slabs],
            config_json=config.model_dump(),
        )
    )

    franchises_file = data_dir / "franchises_2027.json"
    franchises_raw = json.loads(franchises_file.read_text(encoding="utf-8"))
    for f in franchises_raw:
        ind = int(f["retained_indian_count"])
        os_cnt = int(f["retained_overseas_count"])
        rem = int(f["remaining_purse_lakhs"])
        db.add(
            FranchiseModel(
                code=f["code"],
                name=f["name"],
                primary_color=f.get("primary_color", "#3B82F6"),
                home_venue=f["home_venue"],
                retained_spend_lakhs=int(f["retained_spend_lakhs"]),
                initial_remaining_purse_lakhs=rem,
                remaining_purse_lakhs=rem,
                retained_indian_count=ind,
                retained_overseas_count=os_cnt,
                squad_count=ind + os_cnt,
                overseas_count=os_cnt,
                venue_profile_weights=f["venue_profile_weights"],
                retained_archetype_coverage=f["retained_archetype_coverage"],
            )
        )

    shortlist_file = data_dir / "players_2027_shortlist.csv"
    seen_sets: set[int] = set()
    with shortlist_file.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            set_num = int(row["set_number"])
            if set_num not in seen_sets:
                seen_sets.add(set_num)
                db.add(
                    AuctionSetModel(
                        set_number=set_num,
                        set_code=row["set_code"],
                        category=row["set_category"],
                        is_accelerated=False,
                    )
                )

            lot_num = int(row["lot_number"])
            full_name = row["full_name"].strip()
            pid = str(deterministic_player_uuid(lot_num, full_name))
            archetypes = json.loads(row["tactical_archetypes"])
            db.add(
                PlayerModel(
                    id=pid,
                    lot_number=lot_num,
                    set_number=set_num,
                    full_name=full_name,
                    nationality=row["nationality"].strip(),
                    is_overseas=row["is_overseas"].strip().lower() == "true",
                    is_capped=row["is_capped"].strip().lower() == "true",
                    primary_role=row["primary_role"].strip(),
                    tactical_archetypes=archetypes,
                    base_price_lakhs=int(row["base_price_lakhs"]),
                    auction_status=AuctionStatus.UPCOMING.value,
                )
            )
            raw_features = {
                k: row[k]
                for k in (
                    "age",
                    "batting_hand",
                    "bowling_style",
                    "cua",
                    "prev_team_2026",
                    "ipl_total_matches",
                    "ipl_2026_matches",
                    "state_association",
                )
                if k in row and row[k] != ""
            }
            db.add(
                PlayerMetricsModel(
                    player_id=pid,
                    vorp_overall=float(row["vorp_overall"]),
                    pp_impact=float(row["pp_impact"]),
                    mid_impact=float(row["mid_impact"]),
                    death_impact=float(row["death_impact"]),
                    availability_factor=float(row["availability_factor"]),
                    intrinsic_value_lakhs=int(row["intrinsic_value_lakhs"]),
                    raw_t20_features=raw_features,
                )
            )

    db.commit()
    return config


def load_retained_squads(data_dir: Path | None = None) -> dict[str, list[RetainedPlayerView]]:
    """Load official pre-auction retained/traded squads from `retained_squads_2027.json`."""
    if data_dir is None:
        return {}
    retained_file = data_dir / "retained_squads_2027.json"
    if not retained_file.exists():
        return {}
    raw = json.loads(retained_file.read_text(encoding="utf-8"))
    return {
        code.upper(): [RetainedPlayerView.model_validate(item) for item in roster]
        for code, roster in raw.items()
    }


def load_initial_auction_state(db: Session, data_dir: Path | None = None) -> AuctionState:
    """Build the clean pre-auction (seq_id=0) AuctionState from DB seed tables."""
    cfg_row = db.scalar(select(AuctionConfigModel).limit(1))
    config = AuctionConfigData.model_validate(cfg_row.config_json) if cfg_row else AuctionConfigData()
    retained_by_team = load_retained_squads(data_dir)

    franchises: dict[str, FranchiseMutableState] = {}
    for row in db.scalars(select(FranchiseModel)).all():
        franchises[row.code] = FranchiseMutableState(
            code=row.code,
            name=row.name,
            primary_color=row.primary_color,
            home_venue=row.home_venue,
            retained_spend_lakhs=row.retained_spend_lakhs,
            remaining_purse_lakhs=row.initial_remaining_purse_lakhs,
            indian_count=row.retained_indian_count,
            overseas_count=row.retained_overseas_count,
            venue_profile_weights=dict(row.venue_profile_weights),
            archetype_coverage=dict(row.retained_archetype_coverage),
            retained_players=retained_by_team.get(row.code, []),
            acquired_player_ids=[],
        )

    set_map = {s.set_number: s for s in db.scalars(select(AuctionSetModel)).all()}
    metrics_map = {m.player_id: m for m in db.scalars(select(PlayerMetricsModel)).all()}

    players: dict[str, PlayerMutableState] = {}
    for row in db.scalars(select(PlayerModel).order_by(PlayerModel.lot_number)).all():
        aset = set_map[row.set_number]
        m = metrics_map[row.id]
        players[row.id] = PlayerMutableState(
            id=UUID(row.id),
            lot_number=row.lot_number,
            set_number=row.set_number,
            set_code=aset.set_code,
            set_category=aset.category,
            full_name=row.full_name,
            nationality=row.nationality,
            is_overseas=row.is_overseas,
            is_capped=row.is_capped,
            primary_role=row.primary_role,
            tactical_archetypes=dict(row.tactical_archetypes),
            base_price_lakhs=row.base_price_lakhs,
            auction_status=AuctionStatus.UPCOMING,
            metrics=PlayerMetricsView(
                vorp_overall=m.vorp_overall,
                pp_impact=m.pp_impact,
                mid_impact=m.mid_impact,
                death_impact=m.death_impact,
                availability_factor=m.availability_factor,
                intrinsic_value_lakhs=m.intrinsic_value_lakhs,
            ),
        )

    return AuctionState(config=config, franchises=franchises, players=players, active_lot=None, last_seq_id=0)
