#!/bin/sh
# Use an isolated database on the project's local cluster only.
set -eu
cd "$(dirname "$0")/.."
export PGHOST="$PWD/.local/postgres" PGPORT=55439 PGUSER=urvi_admin
unset PGHOSTADDR PGSERVICE PGDATABASE DATABASE_URL PYTHONOPTIMIZE
name="urvi_test_$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(8))')"
createdb --owner=urvi "$name"
trap 'dropdb "$name"' EXIT
DATABASE_URL=$(.venv/bin/python -c 'from backend.database import database_url
import sys
print(database_url().set(database=sys.argv[1]))' "$name")
export DATABASE_URL
.venv/bin/python - "$name" <<'PY'
import sys
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError
from backend.database import database_ready, engine

config = Config("alembic.ini")
with engine.connect() as conn:
    assert conn.scalar(text("SELECT current_database()")) == sys.argv[1]
    assert conn.scalar(text("SELECT current_user")) == "urvi"
assert not database_ready()
command.upgrade(config, "head")
assert database_ready()
command.upgrade(config, "head")
command.check(config)
with engine.begin() as conn:
    previous = conn.scalar(text("SELECT version_num FROM public.alembic_version"))
    conn.execute(text("UPDATE public.alembic_version SET version_num = 'unexpected'"))
assert not database_ready()
with engine.begin() as conn:
    conn.execute(text("UPDATE public.alembic_version SET version_num = :rev"), {"rev": previous})
    conn.execute(text("CREATE TABLE urvi.guard (id integer)"))
try:
    command.downgrade(config, "base")
except DBAPIError as exc:
    if exc.orig.sqlstate != "2BP01":  # dependent objects still exist
        raise
else:
    raise AssertionError("Downgrade removed a nonempty schema")
assert database_ready()
with engine.begin() as conn:
    conn.execute(text("DROP TABLE urvi.guard"))
command.downgrade(config, "base")
assert not inspect(engine).has_schema("urvi")
assert not database_ready()
command.upgrade(config, "head")
assert database_ready()
engine.dispose()
print("Migration round trip passed")
PY
URVI_TEST_DB="$name" .venv/bin/python -W error -m unittest -v backend.tests.integration_auth backend.tests.integration_profiles backend.tests.integration_inventory backend.tests.integration_bookings backend.tests.integration_sales backend.tests.integration_kisan backend.tests.integration_vyapari backend.tests.integration_conversation backend.tests.integration_speech backend.tests.integration_voice
