"""Shared PostgreSQL configuration. Creating the engine does not open a connection."""

import os
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import URL, MetaData, create_engine, inspect, make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "urvi"


class Base(DeclarativeBase):
    metadata = MetaData(schema=SCHEMA)


def database_url() -> URL:
    raw = os.getenv("DATABASE_URL")
    if raw is None:
        return URL.create(
            "postgresql+psycopg", username="urvi", database="urvi",
            query={"host": str(ROOT / ".local/postgres"), "port": "55439"},
        )
    try:
        url = make_url(raw)
        if url.drivername in {"postgresql", "postgresql+psycopg"} and url.database:
            return url.set(drivername="postgresql+psycopg")
    except (ArgumentError, ValueError):
        pass
    raise ValueError("DATABASE_URL must specify a PostgreSQL database")


engine = create_engine(
    database_url(), pool_pre_ping=True, pool_timeout=3,
    connect_args={"connect_timeout": 3, "options": "-csearch_path=public"}, hide_parameters=True,
)


def database_ready() -> bool:
    """Check connectivity, schema existence and all current migration heads."""
    scripts = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    try:
        with engine.connect() as connection:
            applied = MigrationContext.configure(connection).get_current_heads()
            return (
                inspect(connection).has_schema(SCHEMA)
                and set(applied) == set(scripts.get_heads())
            )
    except SQLAlchemyError:
        return False
