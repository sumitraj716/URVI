"""Run Alembic with the same database and model metadata as the API."""

from alembic import context
from sqlalchemy.engine import Connection

from backend.database import Base, SCHEMA, engine
from backend import models  # Register account and session metadata for autogeneration.


def include_name(name: str | None, type_: str, parent_names: dict) -> bool:
    # Never propose dropping tables belonging to unrelated schemas.
    return type_ != "schema" or name == SCHEMA


def migrate(connection: Connection | None = None) -> None:
    context.configure(
        connection=connection,
        dialect_name="postgresql",
        target_metadata=Base.metadata,
        include_schemas=True,
        include_name=include_name,
        literal_binds=connection is None,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    migrate()
else:
    with engine.connect() as connection:
        migrate(connection)
