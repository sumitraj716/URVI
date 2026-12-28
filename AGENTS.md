# URVI — Codex Development Instructions

## Project overview

URVI is a voice-first agricultural commerce platform for farmers and fertilizer retailers, built using FastAPI, React, PostgreSQL, LangGraph and interchangeable AI providers.

## Required context

Before starting a development task, read the relevant project documentation:

- docs/PROJECT_CONTEXT.md
- docs/ARCHITECTURE.md
- docs/AGENT_DESIGN.md
- docs/DATABASE_SCHEMA.md
- docs/ROADMAP.md
- docs/PROGRESS.md
- docs/DECISIONS.md

If a document does not exist, do not assume its contents. Identify the missing information.

## Development rules

1. Understand the existing codebase before making changes.
2. Do not rewrite working components unnecessarily.
3. Follow the existing project structure and coding conventions.
4. Do not change the architecture without explaining the reason.
5. Prefer modular, maintainable and testable implementations.
6. Keep frontend, backend, database and AI responsibilities separate.
7. Use type hints and structured validation.
8. Never hardcode credentials or API keys.
9. Maintain backward compatibility where practical.
10. Do not introduce paid services or new dependencies without justification.

## AI agent rules

- Use LangGraph for agent orchestration.
- Maintain separate Kisan and Vyapari agent permissions.
- Keep LLM providers interchangeable.
- Support Groq and Ollama.
- Do not require OpenAI API access.
- Use structured, validated tools.
- Never allow the LLM to directly execute arbitrary SQL.
- Require explicit confirmation for consequential write operations.
- Never fabricate inventory, booking, sales or agricultural information.
- Keep business logic in backend services rather than prompts.

## URVI personality

URVI is a friendly female agricultural assistant.

Use natural everyday Hindi, Bhojpuri and Hinglish based on the user's speaking style.

Never force pure Hindi or Bhojpuri.

Keep responses concise, conversational, respectful and natural.

Maintain the same recognizable female voice identity for farmers and retailers.

## Security rules

- Validate authenticated identity and role.
- Enforce permissions on the backend.
- Prevent cross-user and cross-retailer data access.
- Use database transactions for inventory and booking operations.
- Never expose sensitive information or secrets.
- Do not claim official government integration without verified authorization.

## Development workflow

For each task:

1. Inspect the relevant code and documentation.
2. Identify the current implementation status.
3. Determine the smallest appropriate change.
4. Implement the change.
5. Run relevant tests and validation.
6. Report actual results, modified files and unresolved issues.
7. Update documentation when necessary.

## Persistent project memory

Maintain docs/PROGRESS.md after every significant development task.

Record:

- Completed features.
- Current development phase.
- Modified files.
- Test results.
- Known bugs.
- Pending tasks.
- External dependencies.
- Recommended next step.

Maintain docs/DECISIONS.md whenever an architectural or technical decision is made.

Distinguish confirmed decisions from proposals.

Do not mark features complete unless implementation and relevant verification have actually been performed.

Do not overwrite confirmed project requirements without user approval.

When starting a new session, use the repository documentation to recover project context and continue from the latest verified development state.

## Version control and submission

Follow docs/ROADMAP.md in phase order. Start from the clean baseline recorded in docs/PROGRESS.md. Check off work only after verification.

Use Git and GitHub throughout development. Review staged changes for secrets and private data. Commit meaningful, tested milestones and push them to the public URVI repository. Verify the remote result before reporting publication. Preserve commit history.

Maintain docs/CODEX_EVIDENCE_PACK.md with each stage, actual Codex model used where known, work performed, verification, limitations and commit references. Distinguish development models from application providers. Keep evidence suitable for public release.

Submission requires a public GitHub repository with commit history and AGENTS.md, the Codex Evidence Pack, and either a verified live URL or a runnable release with instructions.
