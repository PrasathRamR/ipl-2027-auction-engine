from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class BidIncrementSlab(BaseModel):
    up_to_lakhs: int = Field(..., gt=0)
    increment_lakhs: int = Field(..., gt=0)


class AuctionConfigData(BaseModel):
    season_code: str = "IPL_2027_MINI"
    auction_name: str = "TATA IPL 2027 Player Auction"
    auction_date: str = "2026-12-16"
    venue: str = "ITC Grand Goa, India"
    purse_cap_lakhs: int = 13000
    min_squad_size: int = 18
    max_squad_size: int = 25
    max_overseas: int = 8
    min_base_price_lakhs: int = 30
    rtm_enabled: bool = False
    impact_player_enabled: bool = True
    bid_increment_slabs: list[BidIncrementSlab] = Field(
        default_factory=lambda: [
            BidIncrementSlab(up_to_lakhs=100, increment_lakhs=5),
            BidIncrementSlab(up_to_lakhs=200, increment_lakhs=10),
            BidIncrementSlab(up_to_lakhs=500, increment_lakhs=20),
            BidIncrementSlab(up_to_lakhs=100000, increment_lakhs=25),
        ]
    )
    archetypes: list[str] = Field(
        default_factory=lambda: [
            "PP_OPENER",
            "ANCHOR_TOP",
            "SPIN_BASHER_MID",
            "FINISHER",
            "WK_BATTER",
            "PACE_AR",
            "SPIN_AR",
            "PP_PACER",
            "DEATH_PACER",
            "QUALITY_SPINNER",
        ]
    )
    ideal_starter_targets: dict[str, float] = Field(
        default_factory=lambda: {
            "PP_OPENER": 2.0,
            "ANCHOR_TOP": 1.2,
            "SPIN_BASHER_MID": 1.5,
            "FINISHER": 1.8,
            "WK_BATTER": 1.3,
            "PACE_AR": 1.2,
            "SPIN_AR": 1.2,
            "PP_PACER": 1.8,
            "DEATH_PACER": 1.8,
            "QUALITY_SPINNER": 1.8,
        }
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./ipl_auction_2027.db"
    redis_url: str | None = None
    data_dir: str = str(Path(__file__).resolve().parents[2] / "data")
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    default_war_room_franchise: str = "RCB"
    auto_seed: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def data_path(self) -> Path:
        return Path(self.data_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_auction_config(data_dir: Path | None = None) -> AuctionConfigData:
    base = data_dir or get_settings().data_path
    cfg_file = base / "ipl_2027_config.json"
    if cfg_file.exists():
        return AuctionConfigData.model_validate(json.loads(cfg_file.read_text(encoding="utf-8")))
    return AuctionConfigData()
