# PostgreSQL and migrations

## Development database

Run commands from the repository root with PostgreSQL 17 tools on PATH. The [README](../README.md) covers dependencies and startup.

- `sh scripts/postgres.sh start` initializes .local/postgres/data once, starts a separate PostgreSQL cluster and creates the urvi login and database when absent. Use `status` and `stop` for the same cluster. The retired demo and system databases are separate.
- TCP is disabled. The Unix socket uses .local/postgres and port identifier 55439. Local trust relies on the owner-only directory (0700). Processes running as that OS user can also connect as the bootstrap administrator urvi_admin. Use only for single-user local development. The application connects as urvi, the non-superuser database owner.
- For another dedicated database export DATABASE_URL with a postgresql or postgresql+psycopg URL including a database name. No .env file is automatically loaded. Keep credentials out of Git and the browser. The migration user needs permission to create schemas and the version table. The shell scripts always target the local cluster.

## Baseline revision 0001

Alembic records revisions in public.alembic_version. The initial migration creates the empty urvi schema. No accounts, roles for application users, agricultural records or demo rows are seeded. The downgrade uses DROP SCHEMA without CASCADE and fails if objects remain.

## Workflow

1. Apply pending changes with `.venv/bin/alembic upgrade head`. Compare `.venv/bin/alembic current` and `.venv/bin/alembic heads`.
2. For later features, define models using backend.database.Base and import their modules in backend/migrations/env.py so Alembic sees their metadata. Only the urvi schema is included for reflection.
3. Generate a revision with `.venv/bin/alembic revision --autogenerate -m "describe change"`. Review both directions and any data changes before applying it. Run `.venv/bin/alembic check` after upgrading. Review offline SQL with `.venv/bin/alembic upgrade head --sql`.
4. Use `sh scripts/test_migrations.sh` for destructive rollback checks. It creates a uniquely named local test database, checks migration and readiness behavior, and drops only that database on exit. It ignores external DATABASE_URL settings.

## Revision 0002 — Authentication

| Table | Columns and constraints |
| --- | --- |
| urvi.accounts | UUID id primary key, unique username (40 characters maximum), password_hash, role constrained to kisan or vyapari, active flag |
| urvi.login_sessions | Binary token_digest primary key, indexed account_id foreign key with cascading delete, indexed timezone-aware expires_at |

All columns are required. The application generates UUIDs and normalizes usernames. Passwords use Argon2id. Only SHA-256 digests of random session tokens are stored. The browser receives the opaque token in a cookie. Successful sign-ins and registrations also remove expired sessions. Multiple devices may hold separate sessions. Disabling an account blocks requests while inactive. Revoke its sessions before reactivation if prior tokens must stay invalid.

Downgrading below 0002 drops both tables and destroys account data. Use the disposable test database for round trips. There are no seed accounts, profile tables or sales records.
