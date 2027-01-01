# Decision log

## Confirmed

- Retire the previous demo and restart at Phase 1. Preserve the original product brief and follow the seven phases in ROADMAP.md. Earlier test results do not count toward this implementation.
- Follow the stack and safeguards in PROJECT_CONTEXT.md. Keep URVI standalone until the Phase 7 CropCare work and its prerequisite development are ready.
- Maintain public GitHub history, AGENTS.md and a stage-by-stage Codex Evidence Pack. Deliver a live URL or runnable release.

## Open decisions

Business schemas, retailer verification, recovery, voice configuration and release hosting remain undecided. Record proposals separately from accepted decisions.

## Adopted in Phase 1, step 1

- Run FastAPI via Uvicorn and build React with Vite and the Tailwind plugin. A local proxy keeps API calls relative without enabling cross-origin access.
- Keep the first endpoint independent of future services so a successful check has a clear meaning. It only confirms that the API responds.
- Use Python unittest with HTTPX ASGI transport for in-process API tests and Node's built-in runner for client checks. Direct HTTPX transport avoids a deprecated TestClient integration. Pin Python packages and commit the npm lockfile for repeatable installs.

## Adopted in Phase 1, step 2

- Use PostgreSQL 17 locally with a separate socket-only cluster so development does not change existing databases. Allow a backend-only DATABASE_URL override.
- SQLAlchemy provides pooled database access and model metadata. Alembic manages explicit, versioned DDL. Psycopg 3 is the PostgreSQL driver, with binary wheels for local setup. Mako and MarkupSafe are Alembic dependencies.
- Keep the connection search path at public for stable Alembic version tracking. Qualify application objects under urvi to avoid ambiguity with the same-named login. Start with an empty namespace so authentication design remains open for step 3.
- Keep readiness separate from liveness to distinguish database outages from API process failures.

## Adopted in Phase 1, step 3

- Start with username and password authentication to avoid a hosted identity dependency. Allow Kisan self-registration. Reserve Vyapari creation for a trusted operator until dealer verification is designed.
- Use argon2-cffi for Argon2id password storage. Use opaque PostgreSQL sessions for immediate logout and fresh role checks. The eight-hour lifetime and process-local throttling are development defaults.
- Keep the browser and API same-origin. Preserve Host through Vite for Origin checks. Require a custom header on authentication writes. Never persist credentials or tokens in browser storage accessible to React.
- Before public deployment, review HTTPS and proxy configuration, shared throttling, account recovery, credential policy, session administration, audit records and retailer approval.

## Adopted in Phase 2, step 1

- Start with one private profile per account per role. Separate farm and shop tables keep their required fields distinct. A role change does not copy or delete previous profile data. Only the active role's profile is accessible.
- Collect a name and locality plus farm or shop details. Use one main crop and optional acreage as an initial scope. PIN codes are format-checked only. Avoid contact numbers, government identifiers and GPS coordinates at this stage.
- Require an explicit review and confirm action, check the expected account and version on writes and record save metadata in the same transaction. This prevents stale tabs from silently overwriting newer data.
- Public dealer listings, ownership verification and multiple farms or shops require future design decisions.

## Adopted in Phase 2, step 2

- Track whole bags by shop, product name including grade and bag weight. Product name and weight identify a pack and stay fixed. Archive empty items instead of deleting history. Restore privately. Use an optional INR price per bag and per-item inclusive low-stock threshold. The UI suggests five bags, which retailers can change.
- Require a reason for receipts and removals. Record stock changes as signed deltas with server-calculated balances. No sales or reservations are inferred from these adjustments.
- Default to private inventory. Allow explicit item-level sharing with authenticated farmers only. Bind consent to the reviewed shop profile revision so later profile edits cannot publish new details automatically. Sharing persists across restocking unless archived or revoked.
- Distance ranking, verified dealer status, public listings, reservations and pricing policy remain open.

## Adopted in Phase 2, step 3

- Hold whole bags immediately after farmer confirmation. This protects pending requests from overselling. Farmers may cancel any active request. Retailers may reject only pending requests. One active booking per farmer and pack avoids duplicates.
- Require the listing revision at booking and expected status at each transition. Capture the reviewed shop details and price. Hiding a listing or editing a profile prevents new requests against stale details without invalidating existing reservations.
- Use a one-time 12-character URVI pickup code and retailer-entered instructions. The code is an application handover check only. No government verification or payment is involved.
- Manual refresh continues pending real-time updates. Expiry, retailer handling of no-shows, code-at-rest protection and dedicated attempt limits need decisions before production. Sales management remains separate.

## Adopted in Phase 2, step 4

- Record one sale at successful handover to avoid counting cancelled requests or deducting available stock twice. Preserve the booked price. Require the retailer to enter the agreed price if none was recorded.
- Sell available bags directly for walk-ins. Lock stock and check its reviewed version to prevent duplicate submissions. Manual removals remain corrections or losses.
- Use INR gross amounts and India calendar days including today. Keep earlier collections outside the ledger because historical transaction details cannot be verified. Sales do not establish payment status.

Open proposals include paginated reports and auditable reversal entries. Neither is implemented.

## Adopted in Phase 3, step 1

- Use a small asynchronous protocol and existing HTTPX and Pydantic packages to keep agent code independent of vendor SDKs. Groq uses its own account and endpoint. No OpenAI credentials are required.
- Keep Groq as the planned hosted provider. Default development to local Ollama so missing configuration cannot silently send prompts to a hosted service. Require explicit Groq model selection because account availability varies. Use a local model with cloud features disabled for offline work.
- Keep the live probe opt-in with a fixed greeting. Do not expose a generic model endpoint or couple business service availability to inference.

Open decisions include the hosted model choice, evaluation criteria and fallback policy. LangGraph orchestration starts with the role-specific agents.

## Adopted in Phase 3, step 2

- Add and pin LangGraph and its dependencies for the required conditional workflow. Keep the existing provider interface and business services. Disable graph tracing and avoid persisted conversation state in this step.
- Limit provider input to known topic words and output to six labels. Compose factual replies locally. This reduces disclosure and limits unsupported claims at the cost of vocabulary coverage.
- Use the existing farmer projections and same-PIN matching. Keep pickup secrets and confirmed actions in the existing UI. Booking and cancellation requests only guide the farmer to those screens.
- The local project uses Groq GPT-OSS 20B as primary and Ollama Qwen2.5 3B as a manual alternative. The unconfigured repository still defaults to Ollama.

Open work includes broader multilingual evaluation, provider quota controls, conversational confirmation and automatic fallback.

## Adopted in Phase 3, step 3

- Separate the retailer graph from the farmer graph. Share only language helpers and authorized business services. Keep all shop identifiers under backend control.
- Extract the inventory query for reuse and share India calendar boundaries with sales reporting. Use booking creation dates and current status for order queries. Present current stock and exclude archived packs.
- Keep the agent read-only until validated tools and confirmation state are implemented. Limit previews to five rows while retaining full totals.

Open work includes larger report pagination, broader language and time-range evaluation and provider quota controls.

## Adopted in Phase 3, step 4

- Replace free-text label routing with native tool proposals. Retain the text API for standalone connectivity checks. Require one complete call per model turn to bound execution and avoid ambiguous batches.
- Publish schemas derived from strict Pydantic models and validate again at dispatch. Share validation code and keep disjoint role registries. Reuse the installed LangChain Core StructuredTool and existing backend services.
- Preserve local filters, authorization and response rendering. Keep all agent tools read-only while conversation state and confirmations are pending. Do not retry malformed calls or forward business results to a provider.

Proposed for step 5 are expiring, user-bound pending actions and replay protection. These are not implemented in step 4.

## Adopted in Phase 3, step 5

- Add opt-in turn routes to preserve existing single-question clients. Keep one continuation per login and use PostgreSQL for durable structured state across workers and restarts. No transcript or separate checkpoint service is needed.
- Use 15-minute idle and five-minute review windows as development defaults. Rotate the turn ID on every successful follow-up. Require a separate structured decision for the reviewed snapshot. Natural language and model output cannot approve changes.
- Keep authorization and transaction boundaries in the backend. Serialize decisions per session, then use existing service locks and version checks. Consume stale reviews on business conflicts. Keep pickup verification in Bookings.

Open proposals include multiple conversations per login, configurable timeouts, dedicated expiry cleanup and voice-specific confirmation UX.

## Adopted in Phase 4, step 2

- Defer BHASHINI at the user's request. Use ElevenLabs scribe_v2 and eleven_multilingual_v2 with Sarah as the configurable shared default. Regional voice quality remains to be evaluated.
- Keep conversion separate from LangGraph and transaction confirmation. Use raw audio uploads and the existing HTTPX client for provider multipart encoding. This avoids another parser dependency and keeps credentials on the backend.
- Limit short conversions in one worker and avoid automatic retries that could duplicate credit usage. Streaming, fallback and production quota controls remain open.

## Adopted in Phase 4, step 3

Keep a deterministic offline corpus and make credit-consuming speech checks opt-in. Score business details and style separately. Retain strict failures for style differences so later changes can be compared. Preserve the existing speech provider and shared voice during evaluation.

An explicit speaker preference for reply style and script remains a proposal pending regional review.

## Adopted in Phase 4, step 4

- Use one short WebSocket per operation for ordered audio, partial transcripts and disconnect cancellation. Require a matching Origin and authenticated session plus an account UUID in the first message. Browser sockets cannot set the custom HTTP request headers. Existing HTTP guards remain unchanged.
- Use manual end-of-utterance signaling to keep recording under the caller's control. Keep the existing shared voice and pinned HTTPX and websockets packages. Limit concurrent use to one active stream per account in the development worker.
- Defer automatic fallback to step 5 and microphone UI to Phase 5. Shared multi-worker quotas and native-speaker evaluation remain open.

## Adopted in Phase 4, step 5

- Use optional local Whisper small for recognition and installed macOS Lekha for both roles during speech outages. Keep ElevenLabs primary. Avoid automatic disclosure to another hosted service. Lekha preserves a shared female voice across roles but differs from Sarah.
- Isolate pywhispercpp, NumPy and PyAV in a separate environment for local inference and audio format compatibility. Pin versions and verify the model download. The smaller base model distorted meaning in a synthetic Hindi question. Small improved this example but still requires human review.
- Allow one local attempt for unavailable service or quota. Buffer bounded PCM so a lost connection can still yield a complete local transcript. Stop after partial audio output to avoid repeating a reply. Keep transcript and confirmation protections unchanged.
- A more natural regional backup voice and better recognition remain open. BHASHINI remains deferred.

## Adopted in Phase 5, step 1

- Open Ask URVI first for Kisan accounts. Preserve existing role permissions, backend turn decisions and the Vyapari landing screen.
- Use a browser AudioWorklet and the existing socket. Buffer the short MP3 before playback for simple, interruptible decoding without a new dependency. Progressive browser playback remains an option for later latency work.
- Keep only the current exchange in component memory. Require an editable final transcript, a separate send action and explicit review buttons. Restrict reply playback to non-private topics because synthesis may send text to a hosted provider.

## Phase 5, step 1 — Spoken replies

Enable automatic speech by default for eligible Kisan responses after an explicit send gesture. Prepare Web Audio on that gesture so waiting for the backend does not lose browser activation. Keep a session-view toggle, manual replay and a microphone-free greeting check. Preserve the existing privacy exclusions and separate transcript review.

## Confirmed — One tap per Kisan voice question

At the user's request, a detected pause now ends capture and submits the final text by default. This supersedes the separate Send requirement for this mode only. Reuse browser PCM frames to avoid adding a provider or sending audio elsewhere. Prepare playback during the tap and keep the existing restrictions on spoken replies. Manual stop and opt-out preserve transcript review. Voice supplies message text only. Booking and cancellation still require explicit review buttons.

## Confirmed — Kisan voice follow-ups

The microphone tap starts a conversation by default when Auto-send voice and Speak replies are enabled. Listen after replies can be disabled for the previous single-question behavior. Wait for playback completion before opening a new microphone stream, reuse the unlocked context and send the latest turn ID. End conversation stops audio even while waiting for a reply. Keep the existing silence timeout, privacy exclusions, explicit transaction decisions and provider limits.

## Confirmed — Keep private answer text out of speech while continuing follow-ups

For profile, booking and cancellation lookup answers, synthesize only a fixed screen prompt. The browser can then resume hands-free capture. Never interpolate private answer text. Transaction review and outcome screens remain silent. Standalone requests to speak route to local Kisan help before topic inheritance.

## Confirmed — General conversation alongside validated role tools

The requested broader responses need the meaning of the user's message. On the two turn routes, allow general dialogue to send full messages and up to four prior general exchanges to the selected text provider. Keep the existing vocabulary-only restriction for tool selection. Show a disclosure in Ask URVI. Preserve separate Kisan and Vyapari permissions, explicit reviews and backend-written business facts. Use bounded process memory to avoid persisting raw exchanges in PostgreSQL. Groq GPT-OSS 20B is the tested hosted model. Ollama remains selectable without automatic provider switching.

## Confirmed — Gentler speech

Use one per-request ElevenLabs profile for both playback paths and roles. Keep the configured voice and model. Set speed to 0.93, stability to 0.55, similarity boost to 0.75 and style to zero. Set local Lekha to 155 words per minute. These are initial listening preferences. See [ElevenLabs pacing guidance](https://elevenlabs.io/docs/overview/capabilities/text-to-speech/best-practices).
