from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base


def build_engine(database_url: str) -> Engine:
    connect_args = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(database_url, future=True, pool_pre_ping=True, connect_args=connect_args)


class DatabaseManager:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.engine = build_engine(database_url)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    def create_tables(self) -> None:
        Base.metadata.create_all(bind=self.engine)
        # Safe additive schema migration for existing local SQLite / Postgres DBs
        insp = inspect(self.engine)
        if insp.has_table("auction_events"):
            cols = {c["name"] for c in insp.get_columns("auction_events")}
            if "actor_name" not in cols:
                with self.engine.begin() as conn:
                    conn.execute(text("ALTER TABLE auction_events ADD COLUMN actor_name VARCHAR(64)"))

    def session(self) -> Session:
        return self.session_factory()

    def get_session(self) -> Generator[Session, None, None]:
        db = self.session_factory()
        try:
            yield db
        finally:
            db.close()
