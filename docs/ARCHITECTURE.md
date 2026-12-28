# Architecture

## Phase 1, step 1

React renders the status page from frontend/src/main.jsx. Vite builds the application with Tailwind CSS. The development and preview servers forward same-origin /api requests to FastAPI at 127.0.0.1 on port 8000. The Vite proxy is a local development convenience. A separate deployment must route /api to the backend.

GET /api/health in backend/main.py returns HTTP 200 with the Pydantic response `{"service":"urvi-api","status":"ok"}`. It checks process liveness only. The frontend checks on load and manual retry, bypasses cached responses and times out after five seconds. Errors and unexpected payloads show an unavailable state.

## Planned

PostgreSQL, SQLAlchemy and Alembic will provide persistence. Authentication will establish identity and role on the server. Later phases add business services, LangGraph orchestration and speech adapters. All writes must pass through validated, authorized backend services.
