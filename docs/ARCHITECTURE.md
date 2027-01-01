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

Upcoming work adds voice interaction and speech adapters. All writes must pass through validated, authorized backend services.

## Phase 2, step 1 — Private profiles

React Profile.jsx loads the signed-in account's profile via profile.js. Edits stay in component state until the user confirms the review screen. FastAPI routes and Pydantic schemas in backend/profiles.py reuse the role and origin guards. The server obtains the owner from the authenticated session and accepts no account ID in the body.

| Route | Required role | Details |
| --- | --- | --- |
| GET or PUT /api/kisan/profile | Kisan | full_name, village, district, pin_code, main_crop, optional area_acres |
| GET or PUT /api/vyapari/profile | Vyapari | full_name, shop_name, shop_address, district, pin_code |

GET returns null before setup, otherwise an object containing version and details. The client sends X-URVI-Account with the UUID from /api/auth/me to detect account switches. This expectation is optional for GET and mandatory for PUT. It never selects another account.

PUT requires X-URVI-Request set to 1, matching Origin when provided, and a full JSON replacement with details, integer version and boolean confirmed set to true. Use version 0 on creation, then the last saved version. A successful response contains the new version and details. The API returns 401 for missing sessions, 403 for role or account mismatch, 409 for stale data and 422 for invalid fields or missing confirmation. A stale edit must be re-entered after reload.

## Phase 2, step 2 — Fertilizer inventory

Inventory.jsx provides separate views for the signed-in role. inventory.js handles filtering, draft preparation and requests. backend/inventory_routes.py checks permissions and owns transaction boundaries. backend/inventory.py validates input, computes balances and records events. Review and confirmation occur before the client sends a write.

| Route | Behavior |
| --- | --- |
| GET /api/vyapari/inventory | Own active and archived packs, including low-stock and sharing flags |
| POST /api/vyapari/inventory | Create private pack with name, bag_kg, bags, threshold and optional price_inr |
| PATCH /api/vyapari/inventory/{item_id} | Send current version and action. Receive or remove requires positive bags and reason. Settings replaces threshold, nullable price_inr and nullable shared_profile_version. Archive and restore change lifecycle state. |
| GET /api/vyapari/inventory/{item_id}/history | Owner-only changes in descending revision order |
| GET /api/kisan/availability | Shared in-stock packs of active retailers with current matching profile version |

Retailer routes require X-URVI-Account matching the authenticated ID. Writes require the same origin guard as profiles, X-URVI-Request set to 1 and confirmed set to true. Foreign item IDs return 404. Business conflicts return 409. A stale client must refresh and review again. See /docs on the API server for exact schemas.

Availability includes only item ID, listing version, product name, bag weight, bags, optional price, shop name, district and PIN. It excludes owner identifiers, full name, street address, reasons, thresholds and history. The service checks visibility on each request. Already fetched results can remain visible until refresh.

## Phase 2, step 3 — Booking lifecycle

Inventory.jsx opens the reservation form in Bookings.jsx. The client uses bookings.js for authenticated requests. The backend separates HTTP handling in booking_routes.py from business rules in bookings.py. The server checks the session and X-URVI-Account expectation. Writes require the existing origin guard, X-URVI-Request set to 1 and confirmed set to true.

| API | Purpose |
| --- | --- |
| GET /api/bookings | Return only the current farmer's requests or the current shop's bookings, newest first. |
| POST /api/bookings | Farmer submits item_id, listing version and bags. Recheck active retailer, profile sharing, stock, version and duplicate status under locks. Return 201 for a pending hold. |
| PATCH /api/bookings/{booking_id} | Submit action and expected_status. Ready requires instructions. Collect requires code and, for unpriced bookings, price_inr. Return the updated receipt. |

| Start | Actor and action | Result | Stock effect |
| --- | --- | --- | --- |
| Shared listing | Farmer books | Pending | Move available bags to reserved |
| Pending | Retailer accepts | Accepted | Hold remains |
| Pending | Retailer rejects | Rejected | Release hold |
| Accepted | Retailer marks ready | Ready | Hold remains and code is issued |
| Pending, accepted or ready | Farmer cancels | Cancelled | Release hold |
| Ready | Retailer verifies pickup | Collected | Clear hold without changing available bags |

Terminal states allow no more changes. Unauthorized roles get 403 and unrelated booking IDs return 404. Stale, duplicate, insufficient-stock and incorrect-code requests return 409. Validation failures return 422. The shop identifies requests by reference without receiving the farmer's private profile. Only the farmer receives the ready code. Collection or cancellation clears the code and instructions. Receipts use the booked price, with no total until an agreed price is supplied for an unpriced pack. GET responses refresh on tab entry or manual refresh.

## Phase 2, step 4 — Sales management

Both endpoints require the authenticated Vyapari and matching account header. Writes also use the existing request and origin checks.

| Endpoint | Contract |
| --- | --- |
| POST /api/vyapari/sales | Submit item_id, version, bags, price_inr and confirmed=true for a walk-in. Returns 201 with the receipt. |
| GET /api/vyapari/sales | Select period today (default), 7d, 30d or all. Returns period, bags, total_inr and sales in descending time order. |

The service locks the shop account and owned item. Missing or unrelated stock returns 404. Archived, stale or insufficient stock returns 409. Invalid quantities, prices or confirmation return 422. The available balance, stock event and receipt commit together. A walk-in price leaves the listing unchanged.

Booking collection calls the sales service inside the existing transaction. The booked price is fixed. A missing agreed price on an unpriced booking returns 422 and rolls back the transition. Each receipt includes the pack, quantity, unit price, calculated total, timestamp and optional booking reference. Reports exclude pickup codes and personal profiles. The server sums decimal amounts for the authenticated shop using calendar days in Asia/Kolkata.

## Phase 3, step 1 — Text providers

The backend/llm package exposes get_provider(), ChatProvider, ChatRequest, Message, ChatResponse and ProviderError. Configuration is read on demand. No model loads or network calls occur on API startup, health checks or existing business requests. No new endpoint or database object is required.

| Selection | Configuration | Adapter |
| --- | --- | --- |
| ollama (default) | OLLAMA_MODEL defaults to qwen2.5:3b | [Ollama chat](https://docs.ollama.com/api/chat) on 127.0.0.1 port 11434 |
| groq | GROQ_MODEL and GROQ_API_KEY required | [Groq chat completions](https://console.groq.com/docs/api-reference) on api.groq.com over HTTPS |

URVI_LLM_PROVIDER selects one destination. Each call uses an asynchronous HTTPX client with environment proxies and redirects disabled. Only the Groq adapter attaches a bearer credential. URVI_LLM_TIMEOUT_SECONDS bounds the request. ProviderError distinguishes configuration, authentication, rate_limit, rejected, timeout, unavailable and invalid_response. Errors omit upstream bodies. No automatic retries or cross-provider forwarding occur.

## Phase 3, step 2 — Kisan Agent HTTP contract

POST /api/kisan/agent requires the Kisan session, matching X-URVI-Account, X-URVI-Request set to 1 and a matching origin when supplied. The request accepts message (1–500 characters), optional product (1–80 characters) and optional six-digit pin_code. Unknown fields are rejected. Account, role, provider and confirmation flags cannot be supplied in the body.

A successful response contains intent, reply, listings and bookings. Lists are limited to five records each. The graph reads through existing services using synchronous worker nodes after asynchronous tool selection and validation. No database session is held while awaiting inference. Reads use the current user's profile and booking history or the farmer-visible availability projection. Responses use the existing no-store middleware. There is no new table, migration or model-facing database interface.

Missing sessions return 401. Disallowed roles, mismatched accounts and failed request guards return 403. Invalid input returns 422. Provider errors, malformed model output and database failures return 503 without forwarding upstream content.

## Phase 3, step 3 — Vyapari Agent HTTP contract

POST /api/vyapari/agent uses the existing inventory Owner dependency, which checks the active retailer session and matching X-URVI-Account. The request guard requires X-URVI-Request set to 1 and validates Origin when present. Missing authentication returns 401, denied access returns 403, invalid fields return 422 and provider or database failure returns 503. Responses use no-store.

ShopQuestion requires message (1–500 characters). Optional fields are product (1–80 characters), period (today, 7d, 30d or all) and booking status (pending, accepted, ready, collected, rejected or cancelled). Extra fields are rejected. ShopAnswer includes intent, reply, count, inventory and bookings plus applicable period, status, bags, reserved and total_inr fields.

The graph invokes shop_inventory, history or sales_summary after tool validation. The dashboard and agent share stock projections and the backend computes all report totals. Booking creation and sales use the same India calendar boundaries. The graph creates no new persistent state.

## Phase 3, step 4 — Native function calls

Both existing agent routes now use the provider protocol's tool_call method. The ordinary chat method still returns text and rejects unexpected tool calls. ToolRequest adds server-defined function schemas to the shared message format. Adapters normalize [Groq function calls](https://console.groq.com/docs/tool-use/local-tool-calling) and [Ollama function calls](https://docs.ollama.com/capabilities/tool-calling) into a ToolCall with a name and argument object.

Groq requests require tool selection and disable parallel calls. The adapter checks the tool_calls finish reason and decodes JSON arguments. Ollama must report completion with stop and provide an argument object. Both adapters check the assistant role, reject duplicate JSON keys, require a single call and check the advertised function name. The execution node handles role and argument validation separately. Invalid responses produce a generic 503. Client request validation and 401, 403 and 422 behavior remain unchanged.

The [tool catalog](AGENT_DESIGN.md#phase-3-step-4--validated-tools) describes permissions and local bindings. No new database objects, endpoint paths or public write permissions are introduced.

## Phase 3, step 5 — Conversation endpoints

POST /api/kisan/agent/turn and POST /api/vyapari/agent/turn use the same role, account and origin guards as the existing agent routes. The original /agent endpoints remain stateless and read-only. A turn accepts an optional turn_id, message and structured fields. A decision requires only turn_id and decision (confirm or discard). Extra fields are forbidden. The session digest never enters LangGraph.

| Stage | Client behavior |
| --- | --- |
| answer | Read the nested agent answer. Continue with the new turn_id for a related question. |
| clarify | Select a candidate or supply missing details with the new turn_id. |
| review | Display the exact draft.review. Request a separate confirm or discard decision. |
| completed | Show the committed outcome and refresh the relevant business view. |
| discarded | End the conversation without a business change. |

The LangGraph workflow merges validated fields into short-lived memory. It routes reads to the existing role graph and drafts to deterministic backend previews. Database connections close before provider inference. Saving rechecks the active login, role and latest turn after locking the session. Each accepted follow-up rotates the UUID. A successful start without a turn ID replaces that login's current continuation.

Decisions bypass inference. The service locks the login and continuation, verifies expiry and permissions, then uses the existing transactional services. Review consumption and business effects commit together. A rejected business operation rolls back to a savepoint and consumes the stale review. A database failure rolls back the entire transaction. After an uncertain result check business history before retrying.

Missing or expired login returns 401. Role, account and origin violations return 403. Inaccessible selections return 404. Reused, expired or outdated turns and business conflicts return 409. Invalid inputs return 422. Provider and database errors return generic 503 responses.

## Phase 4, step 2 — Speech conversion

Both roles use the same /api/speech routes. FastAPI checks the session, account ID, role, request header and supplied Origin. The single-worker limiter reserves up to 10 requests per account and 60 overall per rolling minute across both endpoints. Invalid inputs can consume a slot. Use shared limits and a provider spending cap before scaling.

backend/speech.py implements SpeechProvider using the existing async HTTPX dependency. The backend sends a fixed filename and multipart audio to [ElevenLabs transcription](https://elevenlabs.io/docs/api-reference/speech-to-text/convert) with automatic language detection. [Speech synthesis](https://elevenlabs.io/docs/api-reference/text-to-speech/convert) uses the configured voice and returns MP3. The host is fixed, redirects and retries are disabled, and each call has a 45-second deadline. Audio is capped at 5 MiB and upstream transcript JSON at 512 KiB.

URVI keeps speech payloads in memory for the request, drops provider metadata, returns generic errors and sets no-store. External provider retention is outside URVI's control. No database migration or LLM call is involved.

## Phase 4, step 4 — Streaming voice

Vite forwards WebSocket upgrades under /api. frontend/src/voice.js opens one same-origin operation and delivers partial text, a final transcript for review or MP3 bytes to the caller. The [streaming guide](STREAMING_VOICE.md) defines the messages and limits. The route is independent of Swagger's HTTP endpoints.

backend/voice_routes.py checks the Origin and login cookie before acceptance, then validates the account UUID and role before reserving the shared speech budget. It checks the session every three seconds and again before sending a final transcript. A bounded eight-frame queue connects the socket reader to the provider. Completion, disconnect, timeout or error cancels outstanding work and releases the per-account slot.

backend/realtime.py calls [ElevenLabs realtime transcription](https://elevenlabs.io/docs/api-reference/speech-to-text/v-1-speech-to-text-realtime) with scribe_v2_realtime. backend/speech.py streams [ElevenLabs speech synthesis](https://elevenlabs.io/docs/api-reference/text-to-speech/stream) using the same voice and model as file synthesis. Credentials remain in backend provider headers. Responses expose only validated transcript text and audio, with generic close codes on failure. There is no new database state.

## Phase 4, step 5 — Speech fallback

The shared speech dependency resolves a per-request policy after authentication and throttling. backend/speech_fallback.py can wrap the existing provider with backend/local_speech.py. Both HTTP and WebSocket requests use this boundary. A single local attempt preserves the input and response formats. When enabled, capture runs independently of hosted recognition and holds at most 960,000 bytes of PCM for the current utterance. Cancellation stops capture. No second voice starts after playback has begun.

The local adapter pipes audio or text to bounded subprocesses with a minimal environment. The isolated backend/speech_worker.py decodes audio using PyAV and runs Whisper small with Hindi and a short agricultural vocabulary. Synthesis checks for the installed Lekha voice, uses a temporary WAV and encodes MP3 locally. The optional packages and model stay outside the main installation and Git. No schema changes. See [fallback policy and limits](SPEECH_FALLBACK.md).

## Phase 5, step 1 — Farmer voice interface

The Kisan account opens FarmerVoice. The existing profile, inventory and bookings views remain accessible. A microphone tap starts a voice session. In hands-free mode, capture and playback alternate on one gesture-unlocked 16 kHz audio context. Each operation releases its own tracks and socket. The session closes the context when it ends. The public urvi-pcm.js AudioWorklet produces signed little-endian PCM at 16 kHz in 100 ms frames. The existing voice.js transport handles the socket. Browser playback uses a complete MP3 decoded by Web Audio. Hiding the page stops media. Switching tabs or signing out unmounts the assistant and aborts pending client requests. Check Bookings after an interrupted confirmation because aborting a request cannot roll back a server commit.

kisan.js sends reviewed text and choices to the existing account-bound farmer turn API. The component holds only the visible exchange and current draft in memory. PostgreSQL remains authoritative for continuation, expiry and transaction decisions. No server routes, dependencies or schema changed.

## Conversational intelligence

The shared turn graph calls backend/agents/dialogue.py through the existing ChatProvider contract. No database rows, IDs or tool results are added to general prompts. After validating the login and turn against PostgreSQL, the API can recall up to four chat pairs from a bounded process cache keyed by session digest and checked against the current turn UUID. Only successful database saves advance the cache. Starting fresh skips prior history. Discard and confirmation clear it. Logout invalidates access through the database. Inaccessible entries can remain until eviction or timeout.

The cache supports 256 sessions per process with a 15-minute idle timer. Restarts, worker changes and eviction lose conversational context. Structured business state continues to use revision 0007. No new dependency, route, schema or provider credentials.
