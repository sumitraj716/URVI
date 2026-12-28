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
