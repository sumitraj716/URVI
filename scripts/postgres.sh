#!/bin/sh
# Dedicated development cluster. Never use DATABASE_URL or a system cluster.
set -eu
cd "$(dirname "$0")/.."
umask 077
root="$PWD/.local/postgres"
data="$root/data"
export PGHOST="$root" PGPORT=55439 PGUSER=urvi_admin PGDATABASE=postgres
unset PGHOSTADDR PGSERVICE

case "${1:-start}" in
  start)
    mkdir -p "$root"
    chmod 700 "$root"
    if [ ! -f "$data/PG_VERSION" ]; then
      initdb -D "$data" -U "$PGUSER" --auth-local=trust --auth-host=reject -E UTF8
    fi
    if ! pg_ctl -D "$data" status >/dev/null; then
      pg_ctl -D "$data" -l "$root/server.log" \
        -o "-c listen_addresses='' -k '$root' -p $PGPORT" start
    fi
    psql -X -v ON_ERROR_STOP=1 <<'SQL'
SELECT 'CREATE ROLE urvi LOGIN' WHERE NOT EXISTS
  (SELECT FROM pg_roles WHERE rolname = 'urvi') \gexec
SELECT 'CREATE DATABASE urvi OWNER urvi' WHERE NOT EXISTS
  (SELECT FROM pg_database WHERE datname = 'urvi') \gexec
SQL
    ;;
  stop|status) pg_ctl -D "$data" "$1" ;;
  *) echo "Usage: sh scripts/postgres.sh [start|stop|status]" >&2; exit 2 ;;
esac
