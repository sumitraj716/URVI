# Agent design requirements

Phase 3 uses LangGraph for orchestration. Both graphs use role-specific validated tools. Kisan handles farmer discovery and bookings. Vyapari handles the authenticated retailer’s inventory, orders and sales. The backend enforces permissions and requires explicit confirmation for consequential writes. Models never execute SQL.

The backend provides interchangeable Groq and Ollama text adapters. Phase 4 covers speech, regional-language evaluation and fallback. Both roles share URVI’s warm female identity. See PROJECT_CONTEXT.md for detailed requirements. Both role-specific graphs support single-turn reads and are available inside the conversation workflow.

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

Responses contain provider, configured model, content and finish_reason. Treat length as incomplete and all text as untrusted. Never execute it or use it as a business record. Tool requests use the separate tool_call method. The conversation workflow handles persistence and explicit confirmation independently of the provider.

## Phase 3, step 2 — Kisan graph

The compiled StateGraph routes one turn to local help or a validated read-only tool. Invocation context holds the backend identity, question and response style. There is no checkpointer. Tracing is disabled during invocation. The provider receives role-specific schemas, fixed instructions and recognized topic words only. Numeric PINs, account IDs, product filters and database results stay local. The backend derives the response intent from the validated function and arguments.

| Intent | Node behavior |
| --- | --- |
| profile | Show crop, village, district and optional acreage or prompt for profile setup. |
| availability, book | Match farmer-visible stock, returning the first five packs. For a booking request, guide the farmer to review a pack in Find fertilizer. |
| bookings, cancel | Show owned booking summaries. Cancellation lists only active requests and directs the farmer to Bookings. Codes and pickup instructions remain in the signed-in booking view. |
| help | Explain supported actions. Recognized dosage questions receive a referral to a qualified agricultural expert. |

Explicit product and PIN filters take precedence. Recognized product names include Urea, DAP, NPK, potash, MOP and SSP. Use the product field for other names. Without a recognized product or explicit filter, the search covers all shared packs. Nearby means a supplied PIN or the farmer's profile PIN. Ask for the missing PIN if necessary.

The backend composes concise Hindi, Bhojpuri or Hinglish replies from the selected records and language cues. A message with no known words stays local. Advice detection and language choice are heuristic. No agricultural knowledge base is connected. Natural-language instructions carry no authority to change data.

## Phase 3, step 3 — Vyapari graph

The retailer graph checks Role.vyapari at entry and keeps identity and filters in per-invocation context. Both agents share product aliases and language cues. Each has its own topic vocabulary, tool schemas and permissions. Tracing is disabled. Only recognized topic words go to the provider. The backend rejects incomplete and unexpected calls and builds replies from shop records locally.

| Label | Read scope |
| --- | --- |
| inventory | Active packs, including private packs. Available and reserved quantities are separate. |
| low_stock | Active packs at or below their alert threshold. |
| bookings | Shop orders by creation period and current status. Excludes pickup codes, instructions and farmer identity. |
| sales | Gross INR, bags and transaction count by sale period. Payment status is outside the report. |
| help | Explain supported topics. Unrecognized messages and recognized dosage requests stay local. |

Explicit filters take precedence. Both agents recognize the product aliases listed above. Unrecognized products in free text may leave the report unfiltered. Use product to narrow by name. The retailer graph recognizes selected date expressions and requests clarification for common unsupported periods. A status filter applies only to bookings. Counts and totals include matches beyond the five-row preview.

The original single-question endpoint provides summaries and guidance. Use a dashboard form or the conversation workflow for confirmed changes. Keep pickup codes in the signed-in booking UI.

## Phase 3, step 4 — Validated tools

The backend defines all eight functions in backend/agents/tools.py. Only the authenticated role's four schemas reach the provider. A dash means the call must supply an empty argument object.

| Role | Function | Accepted arguments | Behavior |
| --- | --- | --- | --- |
| Kisan | farm_profile | — | Read the signed-in farmer's profile |
| Kisan | find_fertilizer | purpose = availability or book | Search shared packs and optionally guide booking |
| Kisan | farmer_bookings | purpose = bookings or cancel | Read owned bookings or show cancellation options |
| Kisan | farmer_help | — | Explain farmer options |
| Vyapari | shop_stock | view = inventory or low_stock | Summarize active stock or alerts |
| Vyapari | shop_bookings | — | Summarize this shop's bookings |
| Vyapari | shop_sales | — | Report this shop's gross sales |
| Vyapari | shop_help | — | Explain retailer options |

The proposal node calls the selected provider once for recognized topics. Local help can bypass inference. The execution node independently checks the session role's registry and graph handler map. It validates strict Pydantic arguments before invoking a LangChain StructuredTool bound to the current request. The tool receives no model-selected identity, SQL, confirmation, price, quantity or private filter. Explicit filters and local parsing retain their existing precedence.

Booking and cancellation modes provide guidance. No tool writes to the database. The backend renders service results directly and sends no second prompt containing private records. A structurally valid selection can still be semantically wrong. Users can verify results in the signed-in screens.

## Phase 3, step 5 — Conversation actions

The model-facing tools stay read-only. A separate LangGraph workflow recognizes limited command phrases or accepts an explicit action. It retains the previous topic, product and applicable filters. Kisan reads can reuse a PIN and retailer reports can reuse a period or booking status. Use a new conversation to clear filters or change tasks.

| Role | Action | Details reviewed |
| --- | --- | --- |
| Kisan | book | Shared pack, shop, bags, listing version, price and total if listed |
| Kisan | cancel | Own active booking and expected status |
| Vyapari | accept, reject | Own shop's pending booking and expected status |
| Vyapari | ready | Accepted booking and pickup instructions |
| Vyapari | receive, remove | Active pack, version, bags, reason and resulting available stock |
| Vyapari | sale | Active pack, version, bags, agreed price per bag, total and resulting available stock |

Use target_id for a pack or booking. A product with one eligible match can resolve automatically. Otherwise select from up to ten candidates or narrow the search. Missing fields are named in draft.missing. Use positive whole bags, reason for adjustments, instructions for readiness and price_inr for an unpriced walk-in. A listed price is the default walk-in price. A farmer booking preserves the listing price, including an unpriced listing.

Only a separate decision carrying the latest review ID may authorize a write. Reject edits during review. Discard and start again to change reviewed details. The model has no decision tool. Status, ownership, active role and stock revision are rechecked by the business services. Ready responses omit the pickup code. Collection and its linked sale still require the signed-in pickup screen.

## Phase 4, step 2 — Speech and user intent

Speech conversion is independent of both graphs. Let the speaker review the transcript before sending a message to the authenticated role's conversation route. Ask for clarification on uncertain products, bag counts, prices and locations. Keep the explicit review and decision flow for writes. A spoken yes only produces text.

Use the shared female voice for short, non-sensitive replies in the speaker's style. Keep pickup in Bookings. SpeechText rejects recognizable standalone 12-digit hexadecimal pickup codes in synthesis text and returned transcripts. This check cannot sanitize recordings before upload or reliably detect spoken secrets.

## Phase 4, step 3 — Regional language checks

Local topic extraction recognizes split DAP and NPK spellings before vocabulary filtering. Both roles recognize additional Bhojpuri cues. The conversation parser handles Devanagari digits, common number words through five, बोरी and plural forms, बैग, bori and bags. A standalone quantity such as दू बोरी चाहीं can start a draft after an availability question. Common ranges and competing counts in booking commands are rejected. Use structured fields for corrections and unsupported forms.

The [evaluation](LANGUAGE_EVALUATION.md) checks the local interpretation before model routing. Style selection is heuristic. Keep the transcript editable and allow the speaker to correct wording before sending an agent turn.

## Phase 4, step 4 — Streaming boundaries

Replace the pending hypothesis on each partial event. A final event ends recognition for one utterance. Show the text for review before a separate role-specific agent turn. The socket accepts no tool requests, decisions, session overrides or voice overrides. Never speak an entire private draft or treat a provider audio commit as a business confirmation. On interruption, discard incomplete speech and stop playback. Cancel on account changes.

## Phase 4, step 5 — Degraded speech

On local fallback, identify the backup voice, clear any prior partial transcript and show the final text so the speaker can check it. Offer typed input if speech fails or a product, quantity or action is uncertain. Local recognition can mishear booking verbs. Never infer missing details or replay a previous turn to recover. The fallback layer has no agent tools and cannot confirm a transaction. LLM selection is unchanged.

## Phase 5, step 1 — Kisan client

Ask URVI displays partial speech while recording. By default a pause sends the final transcript as a message, including on local fallback. Manual stop or disabling Auto-send voice keeps the editable draft and separate Send gesture. The latest turn ID accompanies follow-ups. Listen after replies reopens capture after automatic playback in a microphone-started conversation. Typed messages, greeting checks and manual replays never activate the mic. Pack selection can start a booking preview. Only review buttons submit confirm or discard decisions. Start over abandons an active continuation. The browser offers optional speech for help, public listings and clarification prompts. Standalone speech requests such as “बोल के बताओ” can use general chat on the turn API. Profile, booking history and cancellation lookup answers use a fixed spoken cue independent of the private response. Reviews and outcomes have no playback control. Pickup stays in Bookings.

## Conversational intelligence on both turn routes

After validated slot handling, the LangGraph router prioritizes pending actions and structured requests. Business terms and recognized filter follow-ups use the existing role-specific read graphs. The topic-only provider restriction above applies to these read graphs. Other questions enter a separate text-only node. The provider receives a role label, conversation instructions, recent general exchanges and the new message. The output is a help answer capped at 500 characters. It cannot issue a tool call or a decision. A general exchange resets prior business filters.

The speaker's language guides the response, including Bhojpuri cues. Local checks handle common sensitive patterns, unsupported treatment questions, provider errors, truncated output and some unsupported claims. Vocabulary checks are heuristic and may reject legitimate turns or miss unfamiliar phrasing. Prompt guidance and filtering cannot guarantee factual accuracy. Agricultural RAG remains in Phase 7.
