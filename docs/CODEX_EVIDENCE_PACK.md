# URVI Codex Evidence Pack

## Planning baseline

- Development tool and model — OpenAI Codex, GPT-6.
- Scope — Retired the previous prototype, preserved the product brief, defined seven phases and established project documentation. The retired demo is outside this submission.
- Evidence — Inspect the root commit with `git show $(git rev-list --max-parents=0 HEAD)`. It contains the plan and empty source directories.
- Verification — Review the 29 unchecked roadmap items, local document links and tracked file list. No application tests or release exist at this stage.

## Future entries

For each milestone record phase, task, development model, changes, commit reference, checks and observed results, limitations and any public screenshots or release links. List application models separately when actually tested. Omit credentials, private prompts and personal data.

## Repository publication

- OpenAI Codex (GPT-6) published [the planning baseline](https://github.com/sumitraj716/URVI/commit/991b30022281d9c54983e5d0c1b547a3d7ec89ea) using Git and GitHub CLI.
- Verified public visibility, the default branch and matching local and remote commit IDs. This stage covers version control only.

## Phase 1, step 1 — FastAPI and React

- OpenAI Codex (GPT-6) implemented the [API and frontend foundation](https://github.com/sumitraj716/URVI/commit/51caec1bf451ed2653ef925230a1887b1c8a48f4). No application model was invoked.
- Clean dependency installations and pip check passed. Python unittest passed 2/2 tests for the GET contract and rejected POST. Node passed 7/7 checks covering success, network errors, timeout, HTTP errors, invalid JSON, service identity and unhealthy status. Vite built the production assets.
- Browser verification covered the development server, the production preview with FastAPI stopped and restarted, manual retry and a 360 × 740 viewport with no horizontal overflow. Reproduction steps are in README.md.
- Scope is local API liveness. No database readiness, authorization, voice, agent or deployment claims are made.

## Phase 1, step 2 — PostgreSQL and Alembic

- OpenAI Codex (GPT-6) implemented [database configuration and readiness](https://github.com/sumitraj716/URVI/commit/d1022132fd20c96ee2e1d4cc3bbcfd606f003ea8). No application model was used.
- Verified a fresh dependency install, 8 backend tests, 7 frontend tests and a production build. PostgreSQL 17.12 reported revision 0001 at head. Alembic detected no pending model changes.
- The disposable database test exercised initial and repeated upgrades, revision mismatch, refusal to drop a nonempty schema, downgrade and re-upgrade. During a real local database stop the Vite proxy returned 503 for readiness and 200 for liveness. Readiness returned to 200 after database restart without restarting the API.
- Reproduce with the README verification commands. Scope is local database infrastructure. No external database, user authentication or deployment was tested.

## Phase 1, step 3 — Authentication and role checks

- OpenAI Codex (GPT-6) implemented [accounts, server-side sessions and the sign-in interface](https://github.com/sumitraj716/URVI/commit/6766fb4d881d1415c3bd2e0c855cca42b0cc0dab). No application model was invoked.
- Clean install and dependency checks passed. Verified migration 0002 at head, rollback and re-upgrade, no pending model drift, 8 backend tests, 9 database integration tests, 11 frontend tests and a production build.
- PostgreSQL tests covered both roles, unauthorized and wrong-role requests, duplicate registration, login errors, session switching, revocation, expiry, disabled accounts, separate farmers, validation redaction, origin checks and throttling.
- The Kisan browser flow exposed an origin mismatch. Preserving Host fixed the proxy. Confirmed registration, reload, sign-out, fresh login and signed-out reload. Added a live proxy regression check. See README for reproduction.
- Vyapari was tested through the provisioning function and API. No public deployment, full security review or commerce authorization testing was performed.

## Phase 2, step 1 — Farmer and retailer profiles

- OpenAI Codex (GPT-6) implemented [private profile management](https://github.com/sumitraj716/URVI/commit/5d6eb69d0ef4ed69b37bdf11d595dc261dc28695). No application model was invoked.
- Verified 8 backend unit/API tests, 13 PostgreSQL integration tests and 16 frontend tests. Migration 0003 round trip, metadata check, pip check, live proxy checks and Vite build passed.
- Two users per role tested isolation. Concurrent farmer writes yielded one successful save and one conflict per version, with only accepted saves recorded. Tests also covered invalid details, missing permissions, unconfirmed writes and account deletion.
- Browser checks used a temporary local account with fictional details. Created and reloaded a Hindi farm profile, cancelled an edit, signed out and reassigned the test account locally to Vyapari. Verified a blank shop form and persisted shop details after confirmation. Removed the temporary account. Reproduction steps are in README.
- Checks cover private local profiles only. Retailer verification, inventory, public discovery and deployment remain outside this milestone.

## Phase 2, step 2 — Fertilizer inventory

- OpenAI Codex (GPT-6) implemented [stock management and farmer availability](https://github.com/sumitraj716/URVI/commit/f199f23485b93ef7fb25225120d622bc504070bf). No application model was invoked.
- Passed 8 backend unit/API tests, 20 PostgreSQL integration tests and 23 frontend tests. Verified revision 0004, migration reversal and reapplication, no pending schema drift, pip check, readiness, proxy checks and production build.
- Covered retailer isolation, role checks, invalid and duplicate packs, competing removals, event balances, archive and restore, profile changes, unsharing, zero stock and restocking. An initial create/read mismatch in decimal formatting was corrected and retested.
- Browser verification used two temporary local accounts and simulated stock. A retailer opened eight bags, removed three, saw the alert at five, enabled sharing and inspected history. A separate farmer found the pack by PIN without private shop fields. Both temporary accounts and their test data were removed.
- Reproduce via README. No production or live-commerce validation was performed.

## Phase 2, step 3 — Booking lifecycle

- OpenAI Codex (GPT-6) implemented [reservations, role-scoped history and pickup](https://github.com/sumitraj716/URVI/commit/ecbcdf8e74cc06e1de443e207601fbd7696c166c). No application model was invoked.
- Passed 8 backend unit/API tests, 29 PostgreSQL integration tests and 28 frontend tests. Verified revision 0005, upgrade and rollback, refusal to downgrade with active holds, dependency consistency, schema drift check, proxy origin checks, readiness and Vite production build.
- Verified access denial, confirmation, stale requests, hidden listings, duplicate prevention, price snapshots, release, invalid codes, replay rejection and the event sequence. Last-stock races and simultaneous cancellation and pickup each had one successful outcome.
- Browser test used two temporary accounts and three fictional bags. Confirming two bags left one available and two reserved. After acceptance, instructions, readiness and code-verified pickup, history showed collected with one available and zero reserved. Removed the temporary records. Reproduction steps are in README.
- Verification was local. No sales, deployment, external verification or real-time notification claims are made.

## Phase 2, step 4 — Sales management

- OpenAI Codex (GPT-6) implemented [transactional sales and shop reports](https://github.com/sumitraj716/URVI/commit/44adfe1584a29aa0c50e35a1ab436ed2325093ab). No application AI provider was involved.
- Passed 8 backend unit/API tests, 36 PostgreSQL integration tests and 32 frontend tests. Verified migration round trip, local revision 0006, schema consistency, dependencies, readiness, proxy origin handling and Vite production build.
- Tests covered role and shop isolation, required confirmation, duplicate submissions, concurrent sales against reserved stock, price snapshots, failed collection rollback, agreed prices and IST date boundaries.
- The local browser test used five simulated bags. Reviewing and confirming two at ₹100.25 produced one ₹200.50 entry and left three available with zero reserved. Removed the temporary account and records. See README for reproduction.
- Verification was local. No payments, refunds, historical backfill or production deployment were tested or added.

## Phase 3, step 1 — LLM provider abstraction

- OpenAI Codex (GPT-6) implemented [the text provider interface and adapters](https://github.com/sumitraj716/URVI/commit/26e4e2d4904736e79052246e3b0ee23857da2387). Application inference used Ollama 0.40.19 with qwen2.5:3b for a fixed greeting. It returned assistant text with finish reason stop. The temporary server was stopped after the check.
- Groq was tested using simulated HTTP responses. No Groq key was configured, so hosted inference remains unverified. The CLI reported configuration for missing Groq settings and unavailable for a stopped Ollama server.
- Passed 15 backend unit/API tests, 36 PostgreSQL integration tests and 32 frontend tests. Seven new tests cover selection, validation, request formats, Unicode, authentication isolation, response parsing and failures. Migration round trip, schema comparison, dependencies, readiness, proxy and production build passed.
- Reproduce with the provider and verification commands in README. Connectivity checks do not evaluate language quality, agent behavior or tool accuracy.

## Phase 3, step 2 — Kisan Agent

- OpenAI Codex (GPT-6) built the [read-only LangGraph workflow and authenticated API](https://github.com/sumitraj716/URVI/commit/22143c9a09b6b00606398be5bd7deb0bdd852346). See README for local reproduction.
- Passed 18 backend unit/API tests, 43 disposable PostgreSQL integration tests and 32 frontend tests. Verified dependencies, migration round trip, schema consistency, readiness, endpoint registration, proxy origin checks and production build.
- The integration suite used simulated model replies with real graph routing and database sessions. It checked account isolation under concurrent requests, role enforcement, PIN filtering, private stock exclusion, pickup privacy, malformed output, provider failure and unchanged reservations.
- Live application models were Groq openai/gpt-oss-20b and Ollama qwen2.5:3b. Each classified five synthetic intent examples correctly across availability, order status, farm profile, booking and cancellation. This small smoke test does not establish general language accuracy.
- A separate live Hindi profile question passed through the local frontend proxy, FastAPI, LangGraph and Groq. The agent guided a temporary farmer with no profile to set one up. The account was removed. No production deployment, conversational writes or voice evaluation were performed.

## Phase 3, step 3 — Vyapari Agent

- OpenAI Codex (GPT-6) implemented the [retailer graph, shared reporting logic and authorization tests](https://github.com/sumitraj716/URVI/commit/73dac5e06b21dd3b90000f051ca35f206a6e6b85). Reproduce through the README and API docs.
- Passed 21 backend unit/API tests, 50 PostgreSQL integration tests and 32 frontend tests. Verified dependency consistency, migration round trip, schema drift, readiness, route registration, proxy origins and Vite production build.
- The integration suite used simulated provider responses with real graph execution. Checks covered concurrent retailer isolation, farmer denial, private and archived stock, alert thresholds, reservations, date and product filters, preview limits, pickup privacy, malformed output and unchanged business records.
- Live classifiers used Groq openai/gpt-oss-20b and Ollama qwen2.5:3b. One initial local stock classification failed strict output validation. After clarifying the inventory example, both models returned the expected labels on five synthetic questions each. This small sample provides no general accuracy guarantee.
- A temporary local shop with two bags and a threshold of three returned one low-stock alert through the frontend proxy, API, Groq and LangGraph. Removed the temporary account and stock. No live customer records, production deployment, voice or conversational writes were involved in that check.

## Phase 3, step 4 — Validated tool calling

- OpenAI Codex (GPT-6) implemented [native tool proposals and role-scoped execution](https://github.com/sumitraj716/URVI/commit/fafe143c0ba13fcfa2b9bd7bba3e1d47ea4d82a0) using existing dependencies. Reproduce via README.
- Passed 28 backend unit/API tests, 50 disposable PostgreSQL integration tests and 32 frontend tests. Verified dependency consistency, migration round trip, schema drift, readiness, route registration, proxy checks and production build.
- Offline tests exercised both native response formats, duplicate keys, incomplete and multiple calls, disjoint schemas, unknown names, cross-role requests, extra fields, invalid values and single execution. The database suite ran both compiled graphs with controlled proposals and verified isolation and unchanged business records.
- Live application models were Groq openai/gpt-oss-20b and Ollama qwen2.5:3b. Initial local runs exposed invalid booking arguments and incorrect tool selections. Role-specific guidance and bilingual descriptions improved the results. Each final run matched the expected tool behavior for five farmer and four shop examples. These development examples are a smoke test, not an independent benchmark.
- Separate live Groq checks through the local proxy verified a farmer crop lookup and retailer low-stock alert against synthetic database records. Both temporary accounts and their records were removed. Ollama was tested for native proposal and dispatch using synthetic handlers. No conversational writes or production deployment were tested.

## Phase 3, step 5 — Conversation state and confirmations

- OpenAI Codex (GPT-6) implemented [session-bound continuations and transactional reviews](https://github.com/sumitraj716/URVI/commit/2ec2bf2fb692741f000f6365237548f5e5c06b74). The README includes local reproduction steps.
- Passed 32 backend unit/API tests, 61 disposable PostgreSQL integration tests and 32 frontend tests. Verified dependency consistency, migration round trip, local revision 0007, schema drift, readiness, all four agent routes, proxy origin checks and the Vite production build.
- Tested all eight actions, missing details, ambiguous targets, role and session isolation, expiry, logout, discard, tampering, stale state and simultaneous follow-ups and confirmations. An initially failing unpriced sale test exposed a missing nullable snapshot field. Fixed it and reran the suite.
- Live Groq openai/gpt-oss-20b checks through the proxy covered a farmer profile lookup and discard, then retailer stock lookup, clarification, review and confirmation. The delivery changed two simulated bags to five. Repeating the decision returned 409. Ollama qwen2.5:3b handled farmer booking history and retailer sales with a seven-day follow-up via the backend service. All test accounts and records were removed.
- The models supplied read tool choices. Confirmation ran entirely in the backend. No production deployment, chat UI, voice interaction or real commerce was tested.

## Phase 4, step 2 — ElevenLabs speech

- OpenAI Codex (GPT-6) implemented [speech conversion for both roles](https://github.com/sumitraj716/URVI/commit/41879070202da2ed78ab604e0fcd8a25045fce08). See the [local reproduction steps](../README.md#try-elevenlabs-speech).
- All 38 backend unit/API, 66 disposable PostgreSQL integration and 32 frontend tests passed. Verified dependency consistency, migration round trip, schema revision 0007, readiness, API paths, proxy origin handling and production build. Mocked tests covered both roles, account binding, invalid input, quotas, malformed provider output, redirects, timeouts and safe failures.
- Live requests through Vite and FastAPI used a Kisan session with ElevenLabs eleven_multilingual_v2 and Sarah to generate a synthetic Hindi greeting. A Vyapari session sent that MP3 to scribe_v2. Both returned 200 and the transcript contained नमस्ते and मदद. Removed both temporary accounts. No user recordings or commerce transactions were involved.
- This checks one synthetic round trip. Regional evaluation, microphone interaction, streaming and fallback remain pending. BHASHINI was deferred by request.

## Phase 4, step 3 — Regional language evaluation

- OpenAI Codex (GPT-6) implemented the [evaluator and parser updates](https://github.com/sumitraj716/URVI/commit/d195ad40815ff0dbfb0d4673768dcdbd243c6c5d). See [examples, listening notes and reproduction steps](LANGUAGE_EVALUATION.md).
- Passed 44 backend unit/API, 67 disposable PostgreSQL integration and 32 frontend tests. Verified dependency consistency, migration round trip, schema comparison at 0007, readiness, speech paths, proxy origin checks and production build. Three booking variants reached review without reserving stock and were discarded.
- Offline interpretation improved from 4/6 to 6/6. Live ElevenLabs eleven_multilingual_v2 and scribe_v2 round trips preserved the tested business details in 6/6. The strict run returned nonzero because both Hinglish examples missed style expectations. Three additional synthesized replies were checked by listening. No user audio or real orders were involved.
- This small synthetic sample cannot establish regional speech accuracy or native listener acceptance. No application LLM was needed for these local parsing checks.

## Phase 4, step 4 — Streaming voice interaction

- OpenAI Codex (GPT-6) implemented [streaming speech and browser transport](https://github.com/sumitraj716/URVI/commit/1e16831e516ebf41f63c2f3ce0575a33a8f40d83). See the [local reproduction guide](STREAMING_VOICE.md).
- Passed 48 backend unit/API, 73 PostgreSQL integration and 36 frontend tests, dependency consistency, migration round trip, schema comparison at 0007, readiness, proxy origin checks and production build. The first interruption test raced the test client's portal shutdown. Explicit disconnect and waiting for server cleanup fixed the test. Regression coverage includes idle logout, revocation before final text, cross-origin requests, malformed audio, single-stream limits and cancellation.
- Live synthetic Hindi over Vite used a Kisan session for ElevenLabs eleven_multilingual_v2 streaming synthesis. The client received 48 MP3 chunks and decoded them to 16 kHz PCM. A Vyapari session streamed that audio to scribe_v2_realtime, receiving three partials and final text containing नमस्ते and यूरिया. Counts vary by run. Both temporary accounts were removed.
- The live client used Python WebSockets. The browser transport used simulated sockets and the console example was syntax-checked. No microphone, browser playback, business operation, provider fallback or application LLM was involved.

## Phase 4, step 5 — Local speech fallback

- OpenAI Codex (GPT-6) implemented [speech fallback and isolation](https://github.com/sumitraj716/URVI/commit/789fcdc15fd9a01207500c9d84ac6e585f42a765). See [reproduction steps](SPEECH_FALLBACK.md).
- Passed 59 backend unit/API, 75 disposable PostgreSQL integration and 37 frontend tests. Verified dependency consistency in both Python environments, migration round trip, local revision 0007, schema comparison, proxy origin checks, readiness, production build and code example syntax. Simulated quota, outages, interruption, cancellation, validation rejection and failure of both providers.
- Live ElevenLabs eleven_multilingual_v2 and scribe_v2_realtime stayed primary through Vite, returning 39 audio chunks and three partial transcripts before final text. Without a hosted key, real macOS Lekha and Whisper small returned authenticated HTTP responses and socket results across the two roles. The local synthetic control preserved urea and two bags in MP3 and PCM. WAV and WebM decoding were checked separately. Temporary accounts were removed.
- The six written examples passed. The [strict local speech evaluation](LANGUAGE_EVALUATION.md#phase-4-step-5-local-backup) failed five cases. No physical microphone, real customer recordings or commerce transactions were used. Browser callbacks were tested with simulated sockets. No LLM routing changes.

## Phase 5, step 1 — Farmer voice interface

- OpenAI Codex (GPT-6) implemented [Ask URVI](https://github.com/sumitraj716/URVI/commit/e114f451d7afac352c13b84cd6a5d6bc1924d2c6). Follow the [farmer walkthrough](../README.md#ask-urvi-as-a-farmer).
- Passed 59 backend unit/API, 75 PostgreSQL integration and 44 frontend tests, dependency and migration checks, schema comparison at 0007, proxy checks, readiness and Vite production build. Verified the compiled output contains the PCM worklet.
- Isolated headless Chrome with Playwright Core under ignored .local used a synthetic microphone and the local Lekha and Whisper small worker. Verified mobile layout at 360 × 740 and desktop at 1280 × 950, capture, editable fallback text, help playback and cancellation, permission denial with typed input, navigation and logout. Browser playback was muted. No hardware recording or listening assessment.
- A temporary shared DAP listing reached clarification and a two-bag review for ₹2601.00. Verified no order before confirmation, discarded a review, then confirmed a fresh booking and cancellation and checked both database-backed statuses. Test databases were removed. No hosted speech usage, LLM routing or production rollout in this check.

## Phase 5, step 1 — Playback correction

OpenAI Codex (GPT-6) [enabled automatic playback](https://github.com/sumitraj716/URVI/commit/a811ad5db7b625bcb15cb582185c5fc17f979e70). All 47 frontend tests and the production build passed. In the in-app browser, Hear URVI and a typed नमस्ते reached playback. The automatic reply returned to idle without a second click. No microphone or business operation was used. Physical sound output could not be measured.

## Phase 5, step 1 — Automatic voice submission

OpenAI Codex, GPT-6 developed [f6045cd](https://github.com/sumitraj716/URVI/commit/f6045cd9a5a2155f2b9baf4996c0de5cf6ff635d). Kisan voice now detects a pause, sends the final question and reuses playback prepared by the microphone tap. Manual editing and explicit transaction review remain available.

All 52 frontend tests and the production build passed. A separate local jsdom check used synthetic PCM and mocked speech and agent responses to verify one tap through playback. No live provider or physical audio test was performed for this change. Field noise and pauses can affect detection.

## Phase 5, step 1 — Voice follow-ups

OpenAI Codex, GPT-6 developed [6509bbb](https://github.com/sumitraj716/URVI/commit/6509bbb0bcd12dad3e22ab89f7986d3825231a7d). Ask URVI can reopen the mic after playback with the current conversation ID. Added a session stop and single-question option. All 53 frontend tests and the production build passed. A separate local jsdom simulation with synthetic PCM and mocked services verified three sequential answers from one tap, no recording during playback, stopping, opt-out, silence and screen-only responses. Live speech and physical devices were outside this check.

## Phase 5, step 1 — Silent follow-up fix

OpenAI Codex, GPT-6 developed [8d43d4e](https://github.com/sumitraj716/URVI/commit/8d43d4e90b7c550d37c061070e5440769d21b651). Standalone speech requests bypass prior topics and private lookup answers get a fixed spoken cue. Passed 61 backend tests, 53 frontend tests and production build. The running browser reached playback for two consecutive typed messages including a Hindi speech request. An isolated simulation checked that private text stayed out of synthesis and listening resumed. Physical microphone and speaker output remain unverified.

## Phase 5 — Conversational intelligence

OpenAI Codex, GPT-6 developed [d6b805e](https://github.com/sumitraj716/URVI/commit/d6b805ec2839de435ceb1bae1a20a0ebb1bbc7d1). The application used Groq GPT-OSS 20B for live tests. Added a general dialogue branch, four-exchange context, privacy notice and role isolation tests. Verified 67 backend unit/API, 76 PostgreSQL integration and 53 frontend tests, migrations, dependency and proxy checks, readiness and build. Synthetic live prompts covered Hindi, Hinglish and Bhojpuri. Browser playback started twice with typed input. A separate simulation covered hands-free follow-ups. Regional fluency, full instruction following and physical audio remain unverified. No live Ollama check in this milestone.

## Phase 5 — Voice tuning

OpenAI Codex, GPT-6 developed [27f48eb](https://github.com/sumitraj716/URVI/commit/27f48ebdd79060150261d20c0e52a1285657f2e9). Adjusted speech pacing, greeting and tone instructions. Passed 67 backend tests, 53 frontend tests, build, simulated follow-ups, local WAV generation and readiness. Mocked ElevenLabs requests checked the profile without spending credits. Subjective listening evaluation remains open.
