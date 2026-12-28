# URVI
*Intelligence rooted in the earth.*

URVI is a planned voice-first agricultural assistant for farmers and fertilizer retailers in Bihar, India. The Kisan and Vyapari agents will help people discover fertilizer, manage stock and handle bookings in everyday Hindi, Bhojpuri and Hinglish.

**Phase 1, step 2** — React checks FastAPI liveness. PostgreSQL and Alembic are configured. Authentication and business workflows are pending. URVI has no official government integration.

## Run locally

Tested on macOS with Python 3.12.16, Node.js 26.13.1 and npm 11.20.0. Use Python 3.12 and a compatible Node release (22.12+ or newer LTS). Install PostgreSQL 17 locally and put its bin directory on PATH. On Homebrew with postgresql@17 installed, run `export PATH="$(brew --prefix postgresql@17)/bin:$PATH"`. No API keys are needed. Start both terminals at the repository root.

In the first terminal, create the Python environment and run the API. If Python 3.12 is managed by uv, you can replace the first line with `uv venv --python 3.12 --seed .venv`. Skip environment creation if .venv already exists.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
sh scripts/postgres.sh start
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/python -m uvicorn backend.main:app --reload --reload-dir backend
```

The default setup uses a fresh project-local database. Leave `DATABASE_URL` unset. For an existing dedicated PostgreSQL database, skip the local cluster script and export the same backend URL for Alembic and FastAPI as shown in .env.example. See [database setup](docs/DATABASE_SCHEMA.md) for details.

In the second terminal, install the locked packages and start React.

```sh
cd frontend
npm ci
npm run dev
```

Open [URVI](http://127.0.0.1:5173/) and expect **API connected**. Inspect the [health response](http://127.0.0.1:8000/api/health) or [API docs](http://127.0.0.1:8000/docs). Stop the API with Ctrl+C and click **Check again** to verify the unavailable state. Restart the API and retry to confirm recovery.

Check [database readiness](http://127.0.0.1:8000/api/ready) separately. It returns HTTP 200 when the database is reachable, the schema exists and migration revisions match. Stop both development servers with Ctrl+C and stop the local database from the repository root with `sh scripts/postgres.sh stop`. Stopping preserves data.

## Verify

From the repository root with the local cluster running and migrated, run the following checks.

```sh
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s backend/tests -v
.venv/bin/alembic check
sh scripts/test_migrations.sh
cd frontend
npm test
npm run build
```

Use `npm run preview` in frontend/ to test the built files locally with FastAPI running. Static hosting requires a separate reverse proxy for /api.

## Project guide

- [Product brief](docs/PROJECT_CONTEXT.md) and [seven-phase roadmap](docs/ROADMAP.md)
- [Architecture](docs/ARCHITECTURE.md), [agents](docs/AGENT_DESIGN.md) and [database](docs/DATABASE_SCHEMA.md)
- [Development instructions](AGENTS.md), [progress](docs/PROGRESS.md) and [decisions](docs/DECISIONS.md)

## Submission checklist

- Public GitHub repository with commit history and AGENTS.md
- [Codex Evidence Pack](docs/CODEX_EVIDENCE_PACK.md) covering development stages and models
- Verified live URL or runnable release with setup instructions
