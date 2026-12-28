# Decision log

## Confirmed

- Retire the previous demo and restart at Phase 1. Preserve the original product brief and follow the seven phases in ROADMAP.md. Earlier test results do not count toward this implementation.
- Follow the stack and safeguards in PROJECT_CONTEXT.md. Keep URVI standalone until the Phase 7 CropCare work and its prerequisite development are ready.
- Maintain public GitHub history, AGENTS.md and a stage-by-stage Codex Evidence Pack. Deliver a live URL or runnable release.

## Open decisions

Authentication mechanism, database schema, voice configuration and release hosting remain undecided. Record proposals separately from accepted decisions.

## Adopted in Phase 1, step 1

- Run FastAPI via Uvicorn and build React with Vite and the Tailwind plugin. A local proxy keeps API calls relative without enabling cross-origin access.
- Keep the first endpoint independent of future services so a successful check has a clear meaning. It only confirms that the API responds.
- Use Python unittest with HTTPX ASGI transport for in-process API tests and Node's built-in runner for client checks. Direct HTTPX transport avoids a deprecated TestClient integration. Pin Python packages and commit the npm lockfile for repeatable installs.

## Adopted in Phase 1, step 2

- Use PostgreSQL 17 locally with a separate socket-only cluster so development does not change existing databases. Allow a backend-only DATABASE_URL override.
- SQLAlchemy provides pooled database access and model metadata. Alembic manages explicit, versioned DDL. Psycopg 3 is the PostgreSQL driver, with binary wheels for local setup. Mako and MarkupSafe are Alembic dependencies.
- Keep the connection search path at public for stable Alembic version tracking. Qualify application objects under urvi to avoid ambiguity with the same-named login. Start with an empty namespace so authentication design remains open for step 3.
- Keep readiness separate from liveness to distinguish database outages from API process failures.
