# Architecture

## Phase 1, step 1

React renders the status page from frontend/src/main.jsx. Vite builds the application with Tailwind CSS. The development and preview servers forward same-origin /api requests to FastAPI at 127.0.0.1 on port 8000. The Vite proxy is a local development convenience. A separate deployment must route /api to the backend.

GET /api/health in backend/main.py returns HTTP 200 with the Pydantic response `{"service":"urvi-api","status":"ok"}`. It checks process liveness only. The frontend checks on load and manual retry, bypasses cached responses and times out after five seconds. Errors and unexpected payloads show an unavailable state.

## Phase 1, step 2

FastAPI and Alembic share the SQLAlchemy engine in backend/database.py. It uses synchronous Psycopg 3, connection pre-ping and explicit pool and connection timeouts. The synchronous GET /api/ready route runs in FastAPI's worker thread pool. It reads the database revision through Alembic, compares it with the migration heads on disk and checks for the urvi schema. It returns HTTP 200 when ready or a generic HTTP 503 for database errors, missing schema or revision mismatch. This probe does not detect every possible schema change. Use Alembic checks for model drift.

The API never runs migrations on startup. The React page still checks only process liveness. See [database schema](DATABASE_SCHEMA.md) for storage and migration conventions.

## Planned

Authentication will establish identity and role on the server. Later phases add business services, LangGraph orchestration and speech adapters. All writes must pass through validated, authorized backend services.
