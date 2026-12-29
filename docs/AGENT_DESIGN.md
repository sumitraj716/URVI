# Agent design requirements

Phase 3 uses LangGraph for orchestration. General validated tool calling follows the two role-specific graphs. Kisan handles farmer discovery and bookings. Vyapari handles the authenticated retailer’s inventory, orders and sales. The backend enforces permissions and requires explicit confirmation for consequential writes. Models never execute SQL.

The backend provides interchangeable Groq and Ollama text adapters. Phase 4 covers speech, regional-language evaluation and fallback. Both roles share URVI’s warm female identity. See PROJECT_CONTEXT.md for detailed requirements. Both role-specific graphs support single-turn reads.

## Identity boundary established in Phase 1

Future tools must accept the authenticated identity from the backend. Use Role.kisan and Role.vyapari from backend/models.py and the server dependencies in backend/auth_routes.py. Never take identity or role from chat text or model output. Keep passwords, cookies and session digests out of prompts. Phase 2 profile reads use the session identity and current role. Future agents should call the owner-scoped service and select only fields needed for the task. Keep full names and addresses out of external prompts. Public dealer discovery requires its own approved data view.

## Inventory boundary for future tools

Use the Kisan availability projection for farmer stock queries. Only Vyapari may inspect private balances, alerts and history for the authenticated shop. Future tools must preserve the service's owner checks, confirmation, expected version and transaction boundary. Recheck stock before promising any booking. Never interpret a manual stock correction as a sale. No model or voice integration was added in this step.

## Booking boundary for future agents

Use the authenticated participant and the booking service. Present the pack, shop, quantity and known total before asking for confirmation. Submit the reviewed listing version or expected status. On conflict, refresh and obtain fresh confirmation. Never infer acceptance, collection or payment. Keep pickup codes out of model prompts, speech, transcripts and logs. Use the signed-in UI for code display and entry. This milestone adds no agent or speech provider.

## Sales boundary for future agents

Only a Vyapari may request the signed-in shop's sales report or record a walk-in. Show the pack, quantity, price, total and remaining stock before requesting explicit confirmation. Pass the reviewed version and re-confirm after a conflict. Check history after an uncertain result. Use the booking flow for pickups to prevent duplicate sales. Never infer payments from gross totals or send pickup codes to a model.

## Phase 3, step 1 — Calling a provider

Future LangGraph nodes can receive a ChatProvider through dependency injection. The following example illustrates the shared interface.

```python
from backend.llm import ChatProvider, ChatRequest, ChatResponse, Message

async def greeting(provider: ChatProvider) -> ChatResponse:
    request = ChatRequest(messages=(Message(role="user", content="नमस्ते"),))
    return await provider.chat(request)
```

The caller constructs trusted system messages and validated user and assistant turns. Limit requests to 1–32 messages of up to 16,000 characters each, temperature 0–1 and 1–4096 output tokens. Minimize context before sending it. The adapter does not redact arbitrary input. Keep the shared female persona and role-specific permissions in the agent layer.

Responses contain provider, configured model, content and finish_reason. Treat length as incomplete and all text as untrusted. Never execute it or use it as a business record. Structured tool calls, conversation persistence and confirmation handling remain later steps.

## Phase 3, step 2 — Kisan graph

The compiled StateGraph classifies one turn and conditionally routes to a read-only node. Invocation context holds the backend identity, question and response style. There is no checkpointer. Tracing is disabled during invocation. The classifier receives a fixed instruction and recognized topic words only. Numeric PINs, account IDs, product filters and database results stay local. The backend accepts only a complete, exact intent label.

| Intent | Node behavior |
| --- | --- |
| profile | Show crop, village, district and optional acreage or prompt for profile setup. |
| availability, book | Match farmer-visible stock, returning the first five packs. For a booking request, guide the farmer to review a pack in Find fertilizer. |
| bookings, cancel | Show owned booking summaries. Cancellation lists only active requests and directs the farmer to Bookings. Codes and pickup instructions remain in the signed-in booking view. |
| help | Explain supported actions. Recognized dosage questions receive a referral to a qualified agricultural expert. |

Explicit product and PIN filters take precedence. Recognized product names include Urea, DAP, NPK, potash, MOP and SSP. Use the product field for other names. Without a recognized product or explicit filter, the search covers all shared packs. Nearby means a supplied PIN or the farmer's profile PIN. Ask for the missing PIN if necessary.

The backend composes concise Hindi, Bhojpuri or Hinglish replies from the selected records and language cues. A message with no known words stays local. Advice detection and language choice are heuristic. No agricultural knowledge base is connected. Natural-language instructions carry no authority to change data.

## Phase 3, step 3 — Vyapari graph

The retailer graph checks Role.vyapari at entry and keeps identity and filters in per-invocation context. Both agents share product aliases and language cues. Each has its own topic vocabulary, classifier labels and node permissions. Tracing is disabled. Only recognized topic words go to the provider. The backend rejects incomplete and unexpected labels and builds replies from shop records locally.

| Label | Read scope |
| --- | --- |
| inventory | Active packs, including private packs. Available and reserved quantities are separate. |
| low_stock | Active packs at or below their alert threshold. |
| bookings | Shop orders by creation period and current status. Excludes pickup codes, instructions and farmer identity. |
| sales | Gross INR, bags and transaction count by sale period. Payment status is outside the report. |
| help | Explain supported topics. Unrecognized messages and recognized dosage requests stay local. |

Explicit filters take precedence. Both agents recognize the product aliases listed above. Unrecognized products in free text may leave the report unfiltered. Use product to narrow by name. The retailer graph recognizes selected date expressions and requests clarification for common unsupported periods. A status filter applies only to bookings. Counts and totals include matches beyond the five-row preview.

Requests to change records can only lead to read-only summaries or guidance. Confirmation stays in the existing forms. Keep pickup codes in the signed-in booking UI.
