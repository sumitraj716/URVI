# Target architecture

Phase 1 will initialize React and Tailwind in frontend/ and FastAPI with Pydantic in backend/. PostgreSQL, SQLAlchemy and Alembic will provide persistence and migrations. Authentication will establish identity and role on the server.

Later phases add business services, LangGraph orchestration and speech adapters. All writes must pass through validated, authorized backend services. See PROJECT_CONTEXT.md for requirements. No runtime or endpoints exist yet.
