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

Downgrading below 0002 drops both tables and destroys account data. Use the disposable test database for round trips. Revision 0002 seeds no accounts or business records.

## Revision 0003 — Private profiles

Each profile table uses account_id as its primary key and a cascading foreign key to accounts.id. Common required fields are full_name (100 characters), district (80), pin_code (6) and integer version. Role checks restrict which table the account can access.

- farmer_profiles adds village (100), main_crop (80) and optional positive area_acres NUMERIC(10,3).
- retailer_profiles adds shop_name (120) and shop_address (240).
- profile_events records a generated ID, indexed account_id, role, version and timestamp for each accepted save. It contains no name, address or crop values. Account deletion cascades to events.

Writes lock the account row before checking profile version so concurrent first saves are serialized. The service rechecks active status and role, compares the version, increments it and records an event in the same transaction. First save is version 1. There are no seed profiles. Downgrading to 0002 removes profile and event data.

## Revision 0004 — Stock and history

- urvi.stock_items uses a UUID primary key and cascading owner_id reference to accounts. A unique constraint covers owner_id, whitespace-normalized case-folded name_key and bag_kg (positive NUMERIC(7,3)). The display name is limited to 100 characters. Bags and threshold are nonnegative integers. Optional price_inr is positive NUMERIC(10,2). Other columns are archived, version and nullable shared_profile_version.
- urvi.stock_events references the item with cascading deletion. Each item/version pair is unique. Events record action, signed bag delta, resulting balance, reason and database timestamp. Settings events indicate sharing state but do not reconstruct past prices and thresholds.
- Writes lock the account first, then the existing item. Creation starts at version 1. Edits must match the stored version. A successful change and its event commit together. A rejected change leaves the previous balance and history intact. Archiving preserves history. Account deletion cascades to stock and events.
- This revision introduces no fixtures. Downgrading below 0004 removes inventory and history.

## Revision 0005 — Reservations and pickup

- stock_items.bags is the available count. New reserved starts at zero. Both counts must be nonnegative and their sum cannot exceed one billion. Adjustments operate on available stock. Archiving requires both counts to be zero.
- bookings has a UUID key, farmer and item foreign keys, positive quantity, status, creation time and snapshots of optional price per bag, shop name, district and PIN. The pack name, weight and owner come from the referenced inventory item. A partial unique index prevents two active bookings per farmer and pack. Booking references restrict deletion of linked accounts and stock.
- A unique pickup_code is present only in ready state. The local prototype stores it in readable form for the farmer to retrieve across sessions. Keep database access restricted. Pickup instructions are limited to 240 characters. Neither code nor instructions are copied into events.
- booking_events records booking, actor, status and time once per reached state. Reserve, release and collect also append stock_events in the same database transaction. Their signed deltas refer to available bags, so collection has delta zero.
- Creation locks the acting farmer and shop account before the item. Transitions lock the acting account, scoped booking and item. Version checks and row locks serialize stock changes. Downgrade to 0004 refuses outstanding reservations. With no holds, it still destroys booking history. Run migration tests only against the disposable database.

## Revision 0006 — Sales

- urvi.sales stores a UUID primary key, item_id referencing stock_items, stock_version after the change, positive integer bags, positive numeric(10,2) price_inr per bag and indexed timezone-aware sold_at with a database default.
- Unique (item_id, stock_version) permits one sale per inventory revision. Nullable unique booking_id references bookings for collections. Walk-ins leave it null. The immutable pack supplies owner, name and weight. Foreign keys restrict deletion of referenced records.
- An unpriced booking receives its agreed price at pickup. Totals are derived. No earlier collections are backfilled. Downgrading to 0005 drops all sales without reversing stock changes or pickups. Use a disposable database for rollback tests.

## Revision 0007 — Conversation state

- urvi.conversations uses session_digest as the primary key and a cascading foreign key to login_sessions.token_digest. The login identifies the account. Role is checked on use. Logout and session deletion remove the continuation.
- A unique UUID turn_id rotates after each nonterminal turn. Indexed expires_at is timezone-aware. Inactive continuations expire after 15 minutes and reviews after five. Expired rows are rejected on access and pruned during subsequent saves. Physical deletion may occur later than expiry.
- JSONB state stores a validated topic, language, filters, action details and optional reviewed snapshot. Reasons and instructions may contain user-entered information. No raw chat transcript, model response, login cookie or pickup code is required. Restrict database access.
- Downgrading to 0006 drops continuations and pending reviews. Committed business records are unaffected.
