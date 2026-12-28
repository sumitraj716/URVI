# Agent design requirements

Phase 3 will introduce LangGraph orchestration with role-specific validated tools. Kisan handles farmer discovery and bookings. Vyapari handles the authenticated retailer’s inventory, orders and sales. The backend enforces permissions and requires explicit confirmation for consequential writes. Models never execute SQL.

Plan for interchangeable Groq and Ollama providers. Phase 4 covers speech, regional-language evaluation and fallback. Both roles share URVI’s warm female identity. See PROJECT_CONTEXT.md for detailed requirements. No agents are implemented yet.
