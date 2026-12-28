# Architecture

## Phase 1, step 1

React renders the status page from frontend/src/main.jsx. Vite builds the application with Tailwind CSS. The development and preview servers forward same-origin /api requests to FastAPI at 127.0.0.1 on port 8000. The Vite proxy is a local development convenience. A separate deployment must route /api to the backend.

GET /api/health in backend/main.py returns HTTP 200 with the Pydantic response `{"service":"urvi-api","status":"ok"}`. It checks process liveness only. The frontend checks on load and manual retry, bypasses cached responses and times out after five seconds. Errors and unexpected payloads show an unavailable state.

## Phase 1, step 2

FastAPI and Alembic share the SQLAlchemy engine in backend/database.py. It uses synchronous Psycopg 3, connection pre-ping and explicit pool and connection timeouts. The synchronous GET /api/ready route runs in FastAPI's worker thread pool. It reads the database revision through Alembic, compares it with the migration heads on disk and checks for the urvi schema. It returns HTTP 200 when ready or a generic HTTP 503 for database errors, missing schema or revision mismatch. This probe does not detect every possible schema change. Use Alembic checks for model drift.

The API never runs migrations on startup. The React page still checks only process liveness. See [database schema](DATABASE_SCHEMA.md) for storage and migration conventions.

## Phase 1, step 3

React's Account component uses the same-origin API client in frontend/src/auth.js. FastAPI routes in backend/auth_routes.py delegate credentials and sessions to backend/auth.py. SQLAlchemy models reside in backend/models.py. Use the [account setup instructions](../README.md) to create either role.

| Endpoint | Policy |
| --- | --- |
| POST /api/auth/register | Accept only username and password. Create Kisan and session atomically. Return 201 or 409 for a taken name. |
| POST /api/auth/login | Authenticate either role. Return 200 or a generic 401. |
| POST /api/auth/logout | Revoke the cookie's session and clear the cookie. Return 204 even if already signed out. |
| GET /api/auth/me | Return only the authenticated account ID, username and role. |
| GET /api/kisan/me | Kisan identity only |
| GET /api/vyapari/me | Vyapari identity only |

All authentication writes require `X-URVI-Request: 1` and reject a mismatched Origin when present. Vite preserves the original Host and has CORS disabled. Login and registration together allow 20 attempts per client address per minute per process. Local Vite clients may share a proxy address. Request validation errors omit submitted input. API responses use no-store.

The server issues a random eight-hour session cookie scoped to /api with HttpOnly and SameSite Strict. Secure is enabled except for HTTP loopback development. Each successful login or registration replaces the incoming session. Logout deletes the database row. Requests join the session to the current active account and reject absent, expired or revoked sessions with 401. A valid account with the wrong role receives 403.

Use current_identity or require_role from backend/auth_routes.py on future endpoints. Always scope queries by authenticated owner as well as role. Each tab displays the last fetched identity until refresh or a local action. The server rechecks each protected request.

## Planned

Later phases add business services, LangGraph orchestration and speech adapters. All writes must pass through validated, authorized backend services.

## Phase 2, step 1 — Private profiles

React Profile.jsx loads the signed-in account's profile via profile.js. Edits stay in component state until the user confirms the review screen. FastAPI routes and Pydantic schemas in backend/profiles.py reuse the role and origin guards. The server obtains the owner from the authenticated session and accepts no account ID in the body.

| Route | Required role | Details |
| --- | --- | --- |
| GET or PUT /api/kisan/profile | Kisan | full_name, village, district, pin_code, main_crop, optional area_acres |
| GET or PUT /api/vyapari/profile | Vyapari | full_name, shop_name, shop_address, district, pin_code |

GET returns null before setup, otherwise an object containing version and details. The client sends X-URVI-Account with the UUID from /api/auth/me to detect account switches. This expectation is optional for GET and mandatory for PUT. It never selects another account.

PUT requires X-URVI-Request set to 1, matching Origin when provided, and a full JSON replacement with details, integer version and boolean confirmed set to true. Use version 0 on creation, then the last saved version. A successful response contains the new version and details. The API returns 401 for missing sessions, 403 for role or account mismatch, 409 for stale data and 422 for invalid fields or missing confirmation. A stale edit must be re-entered after reload.
