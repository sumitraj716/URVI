# Agent design requirements

Phase 3 will introduce LangGraph orchestration with role-specific validated tools. Kisan handles farmer discovery and bookings. Vyapari handles the authenticated retailer’s inventory, orders and sales. The backend enforces permissions and requires explicit confirmation for consequential writes. Models never execute SQL.

Plan for interchangeable Groq and Ollama providers. Phase 4 covers speech, regional-language evaluation and fallback. Both roles share URVI’s warm female identity. See PROJECT_CONTEXT.md for detailed requirements. No agents are implemented yet.

## Identity boundary established in Phase 1

Future tools must accept the authenticated identity from the backend. Use Role.kisan and Role.vyapari from backend/models.py and the server dependencies in backend/auth_routes.py. Never take identity or role from chat text or model output. Keep passwords, cookies and session digests out of prompts. Phase 2 profile reads use the session identity and current role. Future agents should call the owner-scoped service and select only fields needed for the task. Keep full names and addresses out of external prompts. Public dealer discovery requires its own approved data view.

## Inventory boundary for future tools

Use the Kisan availability projection for farmer stock queries. Only Vyapari may inspect private balances, alerts and history for the authenticated shop. Future tools must preserve the service's owner checks, confirmation, expected version and transaction boundary. Recheck stock before promising any booking. Never interpret a manual stock correction as a sale. No model or voice integration was added in this step.

## Booking boundary for future agents

Use the authenticated participant and the booking service. Present the pack, shop, quantity and known total before asking for confirmation. Submit the reviewed listing version or expected status. On conflict, refresh and obtain fresh confirmation. Never infer acceptance, collection or payment. Keep pickup codes out of model prompts, speech, transcripts and logs. Use the signed-in UI for code display and entry. This milestone adds no agent or speech provider.

## Sales boundary for future agents

Only a Vyapari may request the signed-in shop's sales report or record a walk-in. Show the pack, quantity, price, total and remaining stock before requesting explicit confirmation. Pass the reviewed version and re-confirm after a conflict. Check history after an uncertain result. Use the booking flow for pickups to prevent duplicate sales. Never infer payments from gross totals or send pickup codes to a model.
