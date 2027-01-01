# Progress

## Current milestone — Phase 5 voice tuning

[27f48eb](https://github.com/sumitraj716/URVI/commit/27f48ebdd79060150261d20c0e52a1285657f2e9) updates backend/speech.py, local_speech.py, agents/dialogue.py, tests/test_speech.py, tests/test_realtime.py and frontend/src/FarmerVoice.jsx. Updated progress, decisions and evidence. Both roles retain the same configured voice. Hear URVI now previews a warmer Hindi greeting.
- Passed 67 backend and 53 frontend tests, production build, simulated follow-ups and API readiness. Local Lekha generated nonempty 16 kHz audio outside the sandbox. Hosted requests were mocked. No new dependencies.
- Next listen to the hosted greeting to judge subjective warmth. Retailer dashboard remains the next roadmap item.

## Phase 5 conversational intelligence

[d6b805e](https://github.com/sumitraj716/URVI/commit/d6b805ec2839de435ceb1bae1a20a0ebb1bbc7d1) adds tool-free general conversation and bounded session context to both turn APIs. Modified backend/agents/conversation.py, backend/agents/dialogue.py, backend/tests/test_dialogue.py, backend/tests/integration_conversation.py, frontend/src/FarmerVoice.jsx, README, architecture, agent design, decisions, progress and evidence.
- Passed 67 backend unit/API tests, 76 disposable PostgreSQL integration tests and 53 frontend tests. Migration round trip, schema comparison, readiness, dependency check, proxy checks, production build and simulated hands-free sequence passed.
- Live Groq GPT-OSS 20B checks covered Hindi recall, Hinglish explanations and Bhojpuri storytelling. The browser played two typed responses and reset successfully. Physical microphone and speakers were not verified. Ollama was not live-tested for this upgrade.
- No new dependencies. Context is worker-local. Replies can omit parts of a request, assume gender or use awkward phrasing. Filters can misclassify mixed requests. Evaluate more regional speech samples. Next roadmap item remains the Phase 5 retailer dashboard. Agricultural retrieval is pending.

## Phase 5, step 1 silent follow-up fix

[8d43d4e](https://github.com/sumitraj716/URVI/commit/8d43d4e90b7c550d37c061070e5440769d21b651) changes backend/agents/conversation.py, kisan.py, kisan_intent.py, backend/tests/test_kisan.py, frontend/src/kisan.js and kisan.test.js. Updated README, agent design, decisions, progress and evidence.
- The running app showed a profile response to a speech request. Standalone speech requests now bypass inherited topics. Private lookup answers play a fixed cue and allow follow-ups.
- Passed 61 backend tests, 53 frontend tests and production build. Two consecutive typed turns reached playback in the running browser. Simulated hands-free testing verified the cue and microphone restart. No physical mic or speaker verification.
- No new dependencies. Speech service limits, recognition errors and vocabulary coverage remain constraints. Next verify hands-free operation on device. Roadmap continues with Phase 5, step 2.

## Phase 5, step 1 voice follow-ups

[6509bbb](https://github.com/sumitraj716/URVI/commit/6509bbb0bcd12dad3e22ab89f7986d3825231a7d) updates frontend/src/FarmerVoice.jsx, farmerAudio.js and farmerAudio.test.js to listen again after playback, carry the latest turn and expose End conversation. Updated README, architecture, agent design, streaming guide, decisions, progress and evidence.
- All 53 frontend tests and production build passed. Isolated React simulation verified three replies from one tap, sequential capture, rotating IDs, manual end, single-question mode, silence and private answers.
- No new application dependencies. Physical microphone, speaker and live provider behavior remain unverified for this change. Speech rate limits and background noise can interrupt a session. Next check real-device timing. The next roadmap item remains Phase 5, step 2, the retailer dashboard.

## Phase 5, step 1 automatic voice submission

[f6045cd](https://github.com/sumitraj716/URVI/commit/f6045cd9a5a2155f2b9baf4996c0de5cf6ff635d) adds pause detection, automatic submission and a manual review option in frontend/src/FarmerVoice.jsx, farmerAudio.js, speechPause.js and farmerAudio.test.js. Updated README, agent design, streaming guide, decisions, progress and evidence.
- All 52 frontend tests and production build passed. An isolated React check with mocked speech and agent responses verified one tap, one final message and one playback.
- No new application dependencies. Speech provider limits and recognition errors remain. Noise and long pauses can affect timing. Physical microphone and speaker verification remains pending. Check timing with real speakers before tuning. Next roadmap item remains Phase 5, step 2, the retailer dashboard.

## Phase 5, step 1 playback fix

[Implementation a811ad5](https://github.com/sumitraj716/URVI/commit/a811ad5db7b625bcb15cb582185c5fc17f979e70) enables automatic playback for eligible replies, a mute option and a Hindi greeting check. Updated frontend/src/FarmerVoice.jsx, farmerAudio.js, farmerAudio.test.js, README, decisions, progress and evidence.
- All 47 frontend tests and production build passed. Verified the greeting and automatic playback after sending नमस्ते in the running in-app browser. System audio capture was unavailable, so physical speaker output remains unverified.
- No new dependencies. Existing speech service limits and local recognition errors still apply. Next roadmap item remains Phase 5, step 2, the retailer dashboard.

## Phase 5, step 1 verified

[Implementation e114f45](https://github.com/sumitraj716/URVI/commit/e114f451d7afac352c13b84cd6a5d6bc1924d2c6) adds [Ask URVI](../README.md#ask-urvi-as-a-farmer) as the Kisan landing screen with manual microphone capture, editable text, optional playback, fallback notices, pack and booking choices and explicit reviews.

- Updated frontend/src/Account.jsx and added frontend/src/FarmerVoice.jsx, farmerAudio.js, kisan.js, kisan.test.js, pcm.test.js and frontend/public/urvi-pcm.js. Updated README, streaming guide, architecture, agent design, decisions, roadmap, progress and evidence.
- Passed 59 backend, 75 disposable PostgreSQL and 44 frontend tests. Dependency, migration, 0007 schema comparison, readiness, proxy, production build and built worklet checks passed. Chrome with a synthetic microphone and local-only speech verified editable transcription, manual correction, playback and interruption, clarification, review without a reservation, discard, confirmed booking and cancellation, permission failure, navigation and logout. The temporary databases were removed.
- No new application dependencies or backend changes. Uses existing speech and Kisan services. Requires a secure context and browser 16 kHz audio support for capture. Playback buffers one short response. Local regional recognition remains unreliable. No physical microphone, human listening test or hosted speech or LLM call in this milestone.
- Next implement Phase 5, step 2, the retailer dashboard, preserving the existing inventory, bookings and sales views. BHASHINI remains deferred.

## Phase 4, step 5 fallback verified with regional limitations

[Implementation 789fcdc](https://github.com/sumitraj716/URVI/commit/789fcdc15fd9a01207500c9d84ac6e585f42a765) adds automatic local speech fallback for both roles and a local-only mode. BHASHINI remains deferred.

- Added backend/local_speech.py, speech_fallback.py, speech_worker.py, requirements-speech.txt, backend/tests/test_fallback.py, scripts/setup_speech.sh and docs/SPEECH_FALLBACK.md. Updated backend/realtime.py, speech.py, speech_routes.py, voice_routes.py, backend/tests/{integration_speech,integration_voice,test_realtime,test_speech}.py, frontend/src/voice.js and its test, scripts/evaluate_language.py, .env.example, README, architecture, agent design, decisions, roadmap, language evaluation, streaming guide, progress and evidence.
- Passed 59 backend unit/API, 75 PostgreSQL integration and 37 frontend tests. Verified dependency consistency in both environments, migrations, schema comparison at 0007, proxy, readiness, build, setup script syntax and streaming example syntax. Healthy ElevenLabs streaming remained primary. Tested authenticated local HTTP and socket conversions without a key. Temporary accounts and trial audio removed.
- Optional isolated dependencies and checksum-verified Whisper small installed under ignored .local/speech. Local output uses macOS Lekha. No schema changes. Text evaluation 6/6. Local speech evaluation 1/6 with action, bag, product and style errors. See [results](LANGUAGE_EVALUATION.md#phase-4-step-5-local-backup).
- Next roadmap item is Phase 5, step 1, the farmer voice interface. Show fallback status and editable transcripts with manual corrections. Regional validation remains open before field use.

## Phase 4, step 4 verified

[Implementation 1e16831](https://github.com/sumitraj716/URVI/commit/1e16831e516ebf41f63c2f3ce0575a33a8f40d83) adds authenticated, interruptible streaming speech for both roles. See the [protocol and local example](STREAMING_VOICE.md).

- Added backend/realtime.py, backend/voice_routes.py, backend/tests/test_realtime.py, backend/tests/integration_voice.py, frontend/src/voice.js, frontend/src/voice.test.js and docs/STREAMING_VOICE.md. Updated backend/main.py, backend/speech.py, frontend/vite.config.js, scripts/test_migrations.sh, README, architecture, agent design, decisions, roadmap, progress and evidence.
- Passed 48 backend unit/API, 73 disposable PostgreSQL integration and 36 frontend tests. Dependency, migration, 0007 schema, readiness, proxy, production build and browser example syntax checks passed. Live synthetic Hindi through Vite produced 48 MP3 chunks and three partial results before the final transcript. Temporary accounts removed.
- No new dependencies or migration. Live speech needs ElevenLabs access, quota and a WebSocket-capable proxy. No known blocking failure. Per-worker limits, 30-second utterances and the previous Hinglish style issues remain. Browser transport tests used simulated sockets. Physical capture, playback controls and regional field tests remain pending.
- Next implement provider fallback in Phase 4, step 5. BHASHINI remains deferred. Preserve explicit transcript review and confirmation.

## Phase 4, step 3 evaluation performed

[Implementation d195ad4](https://github.com/sumitraj716/URVI/commit/d195ad40815ff0dbfb0d4673768dcdbd243c6c5d) adds reusable language checks, broader fertilizer and bag recognition, ambiguity checks and localized clarification when no choices match.

- Added scripts/evaluate_language.py, backend/tests/test_language.py and docs/LANGUAGE_EVALUATION.md. Updated backend/agents/language.py, conversation.py and vyapari_intent.py, backend/tests/integration_conversation.py, README, agent design, decisions, roadmap, progress and evidence.
- Passed 44 backend unit/API, 67 PostgreSQL integration and 32 frontend tests, dependency check, migration cycle, schema comparison at 0007, readiness, proxy checks and production build. Offline corpus improved from 4/6 to 6/6. The strict live run returned a mismatch for both Hinglish styles. All six preserved the tested business fields. Reviewed three additional synthetic replies.
- No new dependency or schema change. Live checks use ElevenLabs and available quota. Open issues include inferred style after transcription, limited number vocabulary and native listener validation of Bhojpuri pronunciation. See [results](LANGUAGE_EVALUATION.md).
- Next roadmap step is streaming voice interaction. Keep transcript review and explicit confirmation separate. BHASHINI remains deferred.

## Phase 4, step 2 verified

[Implementation 4187907](https://github.com/sumitraj716/URVI/commit/41879070202da2ed78ab604e0fcd8a25045fce08) adds authenticated ElevenLabs speech conversion for Kisan and Vyapari. Step 1, BHASHINI, is deferred by request.

- Added backend/speech.py, backend/speech_routes.py, backend/tests/test_speech.py and backend/tests/integration_speech.py. Updated backend/main.py, .env.example, scripts/test_migrations.sh, README, architecture, agent design, decisions, roadmap, progress and evidence.
- Passed 38 backend unit/API, 66 PostgreSQL integration and 32 frontend tests. Dependency checks, migration round trip, schema comparison at 0007, readiness, OpenAPI paths, proxy origin checks and production build passed. Live synthetic Hindi MP3 generation and transcription passed through the local proxy. Removed temporary accounts.
- No new packages or schema changes. Live speech requires internet, an ElevenLabs key with both permissions, an accessible voice and available quota. No known blocking failure. The limiter is process-local and only MP3 was tested live. No microphone UI, streaming or fallback yet.
- Next evaluate Hindi, Bhojpuri and Hinglish recognition and pronunciation with natural variations, fertilizer names and quantities in step 3.

## Phase 3 complete, step 5 verified

[Implementation 2ec2bf2](https://github.com/sumitraj716/URVI/commit/2ec2bf2fb692741f000f6365237548f5e5c06b74) adds session-bound multi-turn conversations with clarifications, expiring reviews, explicit confirmation, discard and replay protection for both roles.

- Added backend/agents/actions.py, backend/agents/conversation.py, backend/conversation_routes.py, backend/migrations/versions/0007_conversation_state.py, backend/tests/test_conversation.py and backend/tests/integration_conversation.py. Updated backend/main.py, backend/models.py, scripts/test_migrations.sh, README, architecture, agent design, database schema, decisions, roadmap, progress and evidence.
- Passed 32 backend unit/API, 61 PostgreSQL integration and 32 frontend tests. Dependency check, migration round trip, schema comparison, readiness, API routes, proxy checks and production build passed. Local revision is 0007. Live Groq checks ran through both HTTP routes and local Ollama checks through the conversation service. Removed all temporary fixtures.
- Fixed unpriced review reload and Hindi booking noun detection. No known blocking failures. One active continuation per login, limited phrase recognition, up to ten target choices. Use structured details for precise requests. Pickup stays in Bookings. No chat UI or voice support yet.
- No new packages. Uses PostgreSQL, LangGraph and the existing providers for read tools. Next start Phase 4, step 1, BHASHINI integration subject to service access and testing.

## Phase 3, step 4 verified

[Implementation fafe143](https://github.com/sumitraj716/URVI/commit/fafe143c0ba13fcfa2b9bd7bba3e1d47ea4d82a0) adds native function selection, strict argument schemas and authorized LangChain tool execution for both LangGraph agents.

- Changed backend/agents/{tools,kisan,kisan_intent,vyapari,vyapari_intent}.py, backend/llm/{__init__,providers,types}.py and backend/tests/{integration_kisan,integration_vyapari,test_kisan,test_tools}.py. Updated README and the architecture, agent design, roadmap, decisions, progress and evidence documents.
- Passed 28 backend unit/API tests, 50 PostgreSQL integration tests and 32 frontend tests. Dependency checks, migration round trip, schema comparison, readiness, route registration, proxy checks and Vite production build passed. Both models passed nine final synthetic tool-selection examples. Verified live Groq execution through both local endpoints and removed temporary data.
- No new packages, API paths or schema changes. Uses existing LangChain Core, LangGraph, Pydantic and HTTPX. Requires a model with native tool support. No known blocking failures. A valid call can still reflect an incorrect interpretation. The graphs permit one read-only call per request and retain no conversation state.
- Next implement Phase 3, step 5, conversation state and explicit confirmations. Bind reviewed actions to the authenticated user and recheck permissions and current business state before execution.

## Phase 3, step 3 verified

[Implementation 73dac5e](https://github.com/sumitraj716/URVI/commit/73dac5e06b21dd3b90000f051ca35f206a6e6b85) adds the authenticated Vyapari graph for inventory, low-stock alerts, booking summaries and gross sales.

- Added backend/agents/{language,vyapari,vyapari_intent}.py, backend/vyapari_routes.py and backend/tests/{test_vyapari,integration_vyapari}.py. Updated backend/agents/{kisan,kisan_intent}.py, backend/{inventory,inventory_routes,main,sales}.py, scripts/test_migrations.sh, README, architecture, agent design, decisions, progress, roadmap and evidence.
- Passed 21 backend unit/API, 50 disposable PostgreSQL integration and 32 frontend tests. Dependency, migration round trip, schema, API readiness, both agent routes, proxy checks and production build passed. Live Groq and Ollama classifications and a live Groq low-stock request passed. Removed the temporary shop and its stock.
- No new dependencies or migration. Existing LangGraph, PostgreSQL, Groq or local Ollama setup applies. Database remains at 0006. No blocking failures observed. Language and time parsing are limited. The graph reads full shop result sets before limiting previews. No agent writes, persistent turns or automatic provider fallback.
- Next implement Phase 3, step 4, validated tool calling with separate permissions for each role. Keep consequential actions behind explicit confirmation.

## Phase 3, step 2 verified

[Implementation 22143c9](https://github.com/sumitraj716/URVI/commit/22143c9a09b6b00606398be5bd7deb0bdd852346) introduces the authenticated read-only Kisan Agent. Farmers can ask about their farm, shared pack availability by product and PIN, booking status and the next steps for booking or cancellation.

- Added backend/agents/{__init__,kisan,kisan_intent}.py, backend/kisan_routes.py and backend/tests/{test_kisan,integration_kisan}.py. Updated backend/main.py, backend/requirements.txt, scripts/test_migrations.sh, README, architecture, agent design, roadmap, decisions, progress and evidence.
- Passed 18 backend unit/API, 43 PostgreSQL integration and 32 frontend tests. Dependency check, migration round trip, schema drift, API readiness, route registration, proxy checks and Vite build passed. Database remains at 0006. Tested both providers live and the complete Groq request path through the local proxy using a temporary account, then removed it.
- Added LangGraph 1.3.6 and its dependencies. Inference requires the configured Groq service or a local Ollama model. No known blocking failures. Language coverage is limited to recognized topic words. PIN matching has no distance ranking. No persistent turns, conversational writes, agronomic recommendations or chat UI yet.
- Next implement Phase 3, step 3, the Vyapari Agent with separate retailer permissions. Keep generalized tool calling and conversational confirmations in their scheduled steps.

## Phase 3, step 1 verified

[Implementation 26e4e2d](https://github.com/sumitraj716/URVI/commit/26e4e2d4904736e79052246e3b0ee23857da2387) adds a shared asynchronous text contract, Groq and Ollama adapters, server-side configuration, safe errors and an opt-in live check.

- Changed .env.example, backend/llm/{__init__,__main__,types,providers}.py, backend/tests/test_llm.py, README and docs for architecture, agent design, roadmap, decisions, progress and evidence. Database revision remains 0006.
- Passed 15 backend unit/API tests including seven provider tests, 36 PostgreSQL integration tests and 32 frontend tests. Dependency checks, migrations, schema comparison, readiness, proxy checks and Vite build passed.
- Live local Qwen2.5 3B returned assistant text. Groq passed offline contract tests only. No credentials were configured for live Groq verification. Existing HTTPX and Pydantic suffice. Live checks require either a running local Ollama model or internet access and Groq credentials with an enabled model.
- No known blocking defects. Text only, no automatic failover or user-facing chat. Next implement the Kisan Agent using LangGraph with authenticated farmer scope. Verify live Groq when configured.

## Phase 2 complete, step 4 verified

[Implementation 44adfe1](https://github.com/sumitraj716/URVI/commit/44adfe1584a29aa0c50e35a1ab436ed2325093ab) adds confirmed walk-in sales, automatic pickup sales and private Vyapari reports.

- Changed backend/main.py, models.py, bookings.py, sales.py, sales_routes.py, migration 0006, integration_bookings.py, integration_sales.py and scripts/test_migrations.sh. Changed frontend/src/Account.jsx, Bookings.jsx, Sales.jsx, sales.js and sales.test.js. Updated README, architecture, schema, agent design, decisions, roadmap, progress and evidence.
- Passed 8 backend unit/API, 36 PostgreSQL integration and 32 frontend tests. Dependency check, migration round trip, schema comparison, API readiness, proxy origin checks and production build passed. Local database is at 0006. Verified a walk-in in the browser and removed the temporary data.
- No known blocking failures or new dependencies. Uses existing Python, PostgreSQL and Node environments and Asia/Kolkata timezone data. Reports load the whole selected period and require refresh. No historical backfill, sale reversals or payment handling.
- Next implement Phase 3, step 1, the interchangeable LLM provider interface for Groq and Ollama.

## Phase 2, step 3

[Implementation ecbcdf8](https://github.com/sumitraj716/URVI/commit/ecbcdf8e74cc06e1de443e207601fbd7696c166c) adds confirmed reservations, role-specific booking actions, pickup instructions, one-time codes and active and historical booking views.

- Backend changes cover booking_routes.py, bookings.py, inventory.py, main.py, models.py, migration 0005 and integration tests for bookings and inventory. Frontend changes cover Account.jsx, Inventory.jsx, Bookings.jsx, bookings.js and bookings.test.js. Updated scripts/test_migrations.sh, README, architecture, agent design, schema, decisions, roadmap, progress and evidence.
- Passed 8 backend unit/API tests, 29 PostgreSQL integration tests and 28 frontend tests. Pip check, migration round trip, active-hold downgrade guard, Alembic check, readiness, proxy checks and Vite production build passed. Local revision is 0005. Verified the browser flow with two temporary accounts, then removed the accounts and simulated records.
- No new dependencies beyond the current Python, PostgreSQL and Node stack. No blocking failures observed. Changes require refresh, holds have no expiry, and pickup codes are readable in the local database while ready. Production code protection, throttling and no-show handling remain open.
- Next implement sales management. Link any collection sale uniquely to its booking and avoid deducting available stock again. Define how to handle packs without a listed price.

## Phase 2, step 2

[Implementation f199f23](https://github.com/sumitraj716/URVI/commit/f199f23485b93ef7fb25225120d622bc504070bf) adds private stock management, adjustments, thresholds, history, archive/restore, optional availability sharing and farmer search.

- Changed backend/main.py, models.py, inventory.py, inventory_routes.py, migration 0004, tests/db_case.py, integration_profiles.py and integration_inventory.py. Updated scripts/test_migrations.sh, frontend/src/Account.jsx, Profile.jsx, Inventory.jsx, inventory.js and inventory.test.js. Updated README, architecture, agent design, schema, decisions, roadmap, progress and evidence.
- Passed 8 backend unit/API tests, 20 disposable PostgreSQL integration tests and 23 frontend tests. Pip check, migration round trip, schema comparison, readiness, proxy checks and Vite build passed. Development database at revision 0004. Verified both roles in the browser with temporary records and removed them.
- Fixed inconsistent decimal serialization between initial save and reload. No known blocking failures. No new dependencies. Existing Python, PostgreSQL and Node environments remain required. Data is shop-reported, availability refresh is manual and search runs locally over the full response. No geographic distances, verified listings or live notifications.
- Next implement the booking lifecycle. Define reservation and release rules before integrating with stock changes. Sales follow bookings.

## Phase 2, step 1

[Implementation 5d6eb69](https://github.com/sumitraj716/URVI/commit/5d6eb69d0ef4ed69b37bdf11d595dc261dc28695) adds authenticated farm and shop profiles, review and confirmation, owner-only reads and edits, stale-save detection and transactional event recording.

- Changed backend/main.py, models.py, profiles.py, migration 0003 and tests/integration_profiles.py. Extended scripts/test_migrations.sh. Updated frontend/index.html, Account.jsx and added Profile.jsx, profile.js and profile.test.js. Updated README, architecture, agent design, schema, decisions, roadmap, progress and evidence.
- Passed pip check, 8 backend unit/API tests, 13 PostgreSQL integration tests, 16 frontend tests, migration round trip, Alembic check, proxy checks and production build. Local revision is 0003. Verified both forms in a browser, including Hindi input, save and reload. Confirmed cancelled farmer edits were discarded. Removed the temporary test account and its records.
- No new dependencies. Existing Python, PostgreSQL and Node environments remain required. No blocking failures observed. Another tab may display previously loaded data until refreshed. PIN and address data are self-reported. No dealer directory, identity verification or multi-farm support yet.
- Next implement fertilizer inventory under Phase 2. Scope writes to authenticated retailers and test same-role isolation. Booking and sales remain pending.

## Phase 1 complete

[Implementation 6766fb4](https://github.com/sumitraj716/URVI/commit/6766fb4d881d1415c3bd2e0c855cca42b0cc0dab) adds Kisan registration, operator-provisioned Vyapari accounts, sign-in, restoration, sign-out, session revocation and server-side role checks.

- Backend changes cover auth.py, auth_routes.py, create_vyapari.py, models.py, main.py, requirements.txt, migration environment and 0002, integration_auth.py and scripts/test_migrations.sh. Added argon2-cffi and its bindings.
- Frontend changes cover Account.jsx, auth.js, auth.test.js, main.jsx, index.html, vite.config.js and check-proxy.js. Updated README, architecture, agent design, schema, roadmap, decisions, progress and evidence.
- Passed 8 backend unit/API tests, 9 disposable PostgreSQL authentication tests, 11 frontend tests, clean Python install, pip check, migration round trip, schema check, production build and live proxy checks. Verified Kisan registration, reload, logout, login and logout persistence in the browser. Removed the temporary account. Vyapari provisioning and access were tested via CLI function and HTTP API.
- Fixed a proxy Host mismatch found during browser testing. No known blocking failures. Current limitations include shared per-process throttling, stale display in other tabs until reload, no account recovery or verified dealer onboarding and local-only testing.
- Next start Phase 2 with farmer and retailer profiles tied to authenticated account IDs. Test ownership across accounts of the same role. No live application release yet.

## Phase 1, step 2

[Implementation d102213](https://github.com/sumitraj716/URVI/commit/d1022132fd20c96ee2e1d4cc3bbcfd606f003ea8) adds a fresh PostgreSQL development cluster, shared SQLAlchemy engine, Alembic baseline and independent readiness endpoint. The retired demo was left untouched.

- Changed .env.example, alembic.ini, backend/database.py, backend/main.py, backend/requirements.txt, backend/migrations/, backend/tests/ and scripts/. Updated README and the architecture, database, decisions, roadmap, progress and evidence documents.
- Tested with PostgreSQL 17.12, SQLAlchemy 2.1.10, Alembic 1.20.1 and Psycopg 3.3.11. Fresh Python install, pip check, 8 backend tests, migration integration script, Alembic check, 7 frontend tests and Vite build passed.
- Confirmed repeat startup, revision 0001 at head and API recovery after stopping and restarting PostgreSQL. No known blocking defects. Local scripts target Unix systems. External hosting and database credentials were not tested.
- Next implement authentication and roles. No account or business tables exist yet. Deployment remains pending.

## Phase 1, step 1

FastAPI and React initialization is complete in [51caec1](https://github.com/sumitraj716/URVI/commit/51caec1bf451ed2653ef925230a1887b1c8a48f4). The entries below this milestone describe earlier planning work.

- Replaced placeholders with backend/main.py, the Python package, pinned requirements and health tests. Added frontend/index.html, Vite config, npm manifests and src/ files for the React status page, styles, API client and tests.
- Updated README.md and the architecture, roadmap, decisions, progress and evidence documents.
- Fresh Python and npm installs passed. Two API tests and seven frontend tests passed. The production build, development proxy, offline state, manual retry and 360 × 740 layout were verified.
- No known blocking defects in this step. npm warned about an unapproved optional fsevents install script. No approval was added. Development and preview both ran successfully.
- Local dependencies are Python 3.12, Node.js and npm. No external services required. See README.md for commands.

Next configure PostgreSQL and Alembic using a fresh database. Authentication and roles follow. A public application release remains pending.

## Reset and planning baseline

Phase 1 is next. No application features are complete. The earlier prototype was retired before Git initialization. Its API and database were stopped. Local database files remain excluded from Git.

- Removed generated backend, frontend, migrations, tests, scripts, dependency environments and build outputs. Added empty backend/ and frontend/ placeholders.
- Preserved docs/PROJECT_CONTEXT.md. Updated AGENTS.md, README.md, .env.example and the architecture, schema, agent, roadmap, progress and decision documents. Started docs/CODEX_EVIDENCE_PACK.md.
- Verification covers documentation and repository contents only. No application tests remain. Runtime defects cannot be assessed.
- External dependencies for the next phase include Python, Node.js and PostgreSQL. No application packages or credentials are required for this baseline.

Next implement and verify FastAPI and React initialization. Record the commit and tests before proceeding to PostgreSQL and Alembic. Release and live URL remain pending.

## GitHub publication

Published the planning baseline in [sumitraj716/URVI](https://github.com/sumitraj716/URVI). GitHub reported public visibility and main as the default branch. The remote main commit matched local commit 991b300 after the initial push. Updated this log and CODEX_EVIDENCE_PACK.md. Phase 1 remains next.
