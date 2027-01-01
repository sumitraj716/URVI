# URVI
*Intelligence rooted in the earth.*

URVI is a planned voice-first agricultural assistant for farmers and fertilizer retailers in Bihar, India. The Kisan and Vyapari agents will help people discover fertilizer, manage stock and handle bookings in everyday Hindi, Bhojpuri and Hinglish.

**Phase 5 in progress** — The Kisan and Vyapari APIs support multi-turn conversations and explicitly confirmed actions. LangGraph uses Groq or Ollama for general dialogue and tool-based reads. ElevenLabs supports file conversion and streaming speech with optional local fallback on macOS. Farmers can speak or type a request in Ask URVI, edit the transcript and review a booking before deciding. Farmers can book shared fertilizer. Retailers can manage inventory, pickups, walk-in sales and sales reports. URVI has no official government integration.

## Run locally

Tested on macOS with Python 3.12.16, Node.js 26.13.1 and npm 11.20.0. Use Python 3.12 and a compatible Node release (22.12+ or newer LTS). Install PostgreSQL 17 locally and put its bin directory on PATH. On Homebrew with postgresql@17 installed, run `export PATH="$(brew --prefix postgresql@17)/bin:$PATH"`. No API keys are needed. Start both terminals at the repository root.

In the first terminal, create the Python environment and run the API. If Python 3.12 is managed by uv, you can replace the first line with `uv venv --python 3.12 --seed .venv`. Skip environment creation if .venv already exists.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
sh scripts/postgres.sh start
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/python -m uvicorn backend.main:app --reload --reload-dir backend
```

The default setup uses a fresh project-local database. Leave `DATABASE_URL` unset. For an existing dedicated PostgreSQL database, skip the local cluster script and export the same backend URL for Alembic and FastAPI as shown in .env.example. See [database setup](docs/DATABASE_SCHEMA.md) for details.

In the second terminal, install the locked packages and start React.

```sh
cd frontend
npm ci
npm run dev
```

Open [URVI](http://127.0.0.1:5173/) and expect **API connected**. Inspect the [health response](http://127.0.0.1:8000/api/health) or [API docs](http://127.0.0.1:8000/docs). Stop the API with Ctrl+C and click **Check again** to verify the unavailable state. Restart the API and retry to confirm recovery.

Check [database readiness](http://127.0.0.1:8000/api/ready) separately. It returns HTTP 200 when the database is reachable, the schema exists and migration revisions match. Stop both development servers with Ctrl+C and stop the local database from the repository root with `sh scripts/postgres.sh stop`. Stopping preserves data.

## Sign in locally

Use test accounts and unique passwords. No accounts are seeded. A username uses 3–40 English letters, numbers or underscores and is stored lowercase. Passwords require 15–128 characters. Both roles use the same sign-in form.

- **Kisan** — Select **Create a Kisan account**, enter your credentials and confirm creation. The browser signs in immediately.
- **Vyapari** — From a trusted terminal at the project root, run `.venv/bin/python -m backend.create_vyapari`. Enter a new username and type the password twice at the hidden prompts. Sign in using those credentials. Public registration cannot grant retailer access.
- Reload to restore the session. **Sign out** revokes the current session. Sign out before sharing the device.

This setup is for local development. The database trusts processes under the same OS user. Retailer provisioning assumes a trusted operator. Recovery, verified retailer onboarding and production deployment are pending.

## Conversational intelligence

Use the authenticated Kisan or Vyapari turn API with a configured [provider](#check-an-llm-provider). For the tested hosted setup, set `URVI_LLM_PROVIDER=groq` and `GROQ_MODEL=openai/gpt-oss-20b` with your Groq key in the backend environment. Restart the API after changing configuration. Ollama remains a manual local alternative. The single-question APIs retain their earlier behavior.

In Ask URVI try “कल मेरी कविता प्रतियोगिता है।” Then ask “मैंने किस प्रतियोगिता की बात की थी?” API clients send the latest turn ID with each follow-up. Use **Start over** to discard the conversation.

General chat sends the current message and up to four recent general exchanges to the configured model. Avoid private or sensitive information. The server keeps that context in memory for up to 15 minutes of inactivity. Restarting or switching workers can lose it. Business records stay out of chat prompts. Replies are short for voice playback. General answers can be wrong. Verified agricultural retrieval is still pending.

## Ask URVI as a farmer

Sign in as a Kisan at [URVI](http://127.0.0.1:5173/). **Ask URVI** opens first. Use an HTTPS or loopback browser with microphone permission and a 16 kHz AudioWorklet-capable audio context. Configure [ElevenLabs](#try-elevenlabs-speech) or the [local speech worker](docs/SPEECH_FALLBACK.md) for audio. Typed requests remain available without a microphone. Tool-based reads need a configured [LLM provider](#check-an-llm-provider).

1. Leave **Auto-send voice**, **Speak replies** and **Listen after replies** on and select **Tap to speak** once. Wait for Listening, speak and pause for about 1.3 seconds. URVI stops recording and sends the final text automatically. Wait for **Listening** after each spoken reply to ask another question. **End conversation** stops audio. Eight seconds without speech also stops listening. Uncheck **Listen after replies** for one question per tap. Speech can go to ElevenLabs and use credits. Keep credentials and pickup codes private.
2. To edit before sending, tap the red square before the pause or turn off **Auto-send voice** before recording. Check products, quantities and booking verbs, especially with local fallback. Correct the text or type a request and select **Send to URVI**. A recording that reaches the 30-second limit stays a draft.
3. Use **Hear URVI** to test a greeting without recording. **Speak replies** is on by default when you open Ask URVI. Send `नमस्ते` for an automatic reply. Uncheck the box to silence automatic playback, or select **Listen to reply** for manual playback. Speech synthesis may consume ElevenLabs credits. Playback starts after the complete MP3 arrives. Profile and booking answers use a generic spoken cue so private details stay on screen. Reviews and outcomes remain silent. Use **Start over** for a new request.
4. With a shared test pack available, try `DAP book karo`, choose a pack if prompted and enter `दू बोरी`. Check the shop, pack, quantity and listed total. Use **Discard** to stop. **Confirm booking** reserves stock in the connected database. For `cancel booking`, check the booking reference before **Confirm cancellation**. Spoken agreement cannot approve either action.
5. Open **Bookings** to verify the outcome, especially after a connection failure. Changing tabs clears the visible turn. The existing server-side expiry and review rules apply.

## Manage a private profile

Sign in and complete the form for your role. Use fictional details while testing.

- **Kisan** — Enter full name, village, district, six-digit PIN code and main crop. Acres are optional, positive and allow up to three decimal places.
- **Vyapari** — Enter full name, shop name, shop address, district and six-digit PIN code. This does not publish a dealer listing or verify the shop.

Choose **Review details** to check the draft. Choose **Go back** to correct it or **Confirm and save** to persist it. Reload to verify the saved profile. Choose **Edit profile** to change it or **Cancel** to discard edits. If another tab saved a newer version, reload and reapply your changes. Close other tabs on shared devices because they can still display previously loaded details.

## Manage fertilizer stock

Use fictional products and shop details for local testing. No stock is seeded.

1. Sign in as Vyapari and open **Inventory → Add fertilizer**. Enter the name including grade, weight in kilograms per bag, opening bag count, low-stock threshold and optional price in rupees per bag. Review and confirm. New items are private.
2. Use **Receive** for deliveries and **Remove** for corrections or losses. Enter whole bags and a reason. Review the resulting balance before saving. These adjustments do not record sales. **History** shows changes and balances. **Low stock** includes active items at or below their threshold.
3. To share an item, complete the shop profile and open the item's **Settings**. Select **Share with signed-in farmers**, review the shop name, district and PIN, then confirm. Clear the checkbox to stop sharing. Saving the shop profile again requires re-enabling sharing for each pack.
4. Sign in as Kisan and select **Find fertilizer**. Search by fertilizer, shop, district or PIN. Use **Refresh** for changes. Only shared packs with positive balances appear. An empty shared pack reappears after restocking unless sharing was disabled.
5. Archive empty items to hide them from active inventory. Restore from **Archived** to reuse a pack privately. If stock changes during an edit, cancel, refresh and review the latest balance before retrying.

## Book and collect fertilizer

Use two separate browser sessions or sign out between roles. Start with a shared, in-stock pack as described above. Use **Refresh** on the Bookings tab to see the other account's changes.

1. **Kisan** — Open **Find fertilizer → Book**, enter a whole number of bags, then select **Review booking**. Check the pack, shop, quantity and total if priced. **Confirm booking** creates a pending request and holds the bags immediately. If the listing changes, return to the results, refresh and review again.
2. **Vyapari** — Open **Bookings → Active**. Match the reference and quantity. Confirm acceptance or rejection. After acceptance, choose **Mark ready**, enter pickup instructions for the farmer and confirm.
3. **Kisan** — Wait for **Ready** before visiting. Show the booking reference and private 12-character URVI code only to the retailer at pickup. This code is for the local app only.
4. **Vyapari** — Select **Confirm pickup** for that reference, enter the farmer's code and confirm the handover. Both parties can find the collected request under **History**.

Only one active booking per farmer and pack is allowed. Farmers can cancel pending, accepted or ready requests before collection. Cancellation and rejection release the bags. Holds have no automatic expiry. Collection consumes the hold without a second deduction. A successful pickup records one sale. For a booking without a price, enter the agreed price per bag before confirming. Otherwise the original booking price applies. After a connection error, check Bookings before retrying.

## Record and review sales

1. Sign in as a Vyapari and open **Sales**. For a counter purchase without a booking, choose **New walk-in sale**. Choose an active pack, enter the bags and check the INR price per bag. Changing this price affects only this sale.
2. Choose **Review sale** and check the total and remaining bags. **Confirm sale** deducts available stock and records the sale together. Reserved bags stay protected. After a connection error, refresh the report and check history before trying again.
3. For a booked purchase use **Confirm pickup** in **Bookings** only. Check the booking reference in Sales after pickup.
4. Select today, the last 7 or 30 calendar days including today (India time), or all time. Compare gross sales, bags and transactions with the individual entries. Use **Refresh** to see new activity.

Reports start with sales recorded from migration 0006 onward. URVI does not process payments, returns or refunds. Confirmed sales cannot be edited in the app.

## Check an LLM provider

The business APIs and automated tests run without a model or key. Agent tool selection requires a running provider and a model that supports native function calls. Run the optional checks below from the repository root. Settings come from the backend process environment. URVI does not load .env automatically. Never put secrets in frontend variables, Git or chat.

### Local Ollama

Start Ollama with `OLLAMA_NO_CLOUD=1 ollama serve` in a separate terminal if it is stopped. Check `ollama list` for the installed model. If needed, `ollama pull qwen2.5:3b` downloads model files. Use a locally installed text model.

```sh
URVI_LLM_PROVIDER=ollama OLLAMA_MODEL=qwen2.5:3b .venv/bin/python -m backend.llm
```

### Hosted Groq

Choose a chat model enabled for your account from [Groq models](https://console.groq.com/docs/models). Export `GROQ_MODEL` and `GROQ_API_KEY` through your shell or secret manager. The following command sends one fixed greeting prompt to Groq and may consume provider quota.

```sh
URVI_LLM_PROVIDER=groq .venv/bin/python -m backend.llm
```

A successful check prints the provider and finish reason without showing the generated text. A nonzero exit signals a failure. For configuration errors check the provider, model, Groq key if applicable, and timeout. For unavailable or timeout errors check connectivity and model readiness. The default timeout is 60 seconds. Set `URVI_LLM_TIMEOUT_SECONDS` above zero and up to 300 for slower loads. Run `.venv/bin/python -m unittest backend.tests.test_llm` for offline adapter tests.

## Verify tool calling

The provider greeting above tests text generation only. For live tool checks, try the authenticated agent examples below. The tested models are Groq `openai/gpt-oss-20b` and local Ollama `qwen2.5:3b`. Ask in ordinary language. The API accepts no client-supplied tool name, arguments, identity or confirmation flag in the request body.

A valid request returns the existing structured agent response. If a provider returns plain text, malformed arguments or multiple calls, the API returns a generic 503 and skips execution. Check model support and provider availability before retrying. No automatic retry or provider switch occurs.

Run `.venv/bin/python -W error -m unittest backend.tests.test_tools` for offline validation checks. Run the migration suite below for both graphs with isolated accounts. See the [role-specific tool catalog](docs/AGENT_DESIGN.md#phase-3-step-4--validated-tools).

## Try the Kisan Agent

1. Install the updated backend requirements and choose a provider as described above. When using a trusted, shell-compatible local .env, run `set -a; source ./.env; set +a` in the backend terminal before starting Uvicorn. Keep the frontend terminal separate. With the default Ollama configuration, start the local model server.
2. Sign into [URVI](http://127.0.0.1:5173/) as a Kisan. In the same browser open [the local identity endpoint](http://127.0.0.1:8000/api/auth/me) and copy your account ID.
3. In [API docs](http://127.0.0.1:8000/docs), open **POST /api/kisan/agent** and choose **Try it out**. Use your ID for X-URVI-Account and 1 for X-URVI-Request. The browser sends the existing session cookie. Try this request with a test PIN.

```json
{"message":"हमरा खाद चाहीं।","product":"DAP","pin_code":"800001"}
```

Try `{"message":"मेरी फसल क्या है?"}` or `{"message":"meri booking ka status kya hai"}` for account-specific reads. The response includes a reply and up to five listings or bookings. For nearby searches, supply a PIN or use a phrase such as “पास में डीएपी कहाँ मिलेगा” with a saved profile. Matching uses the same PIN. Results depend on current shop sharing.

This single-question endpoint is read-only. Use the conversation endpoint below for booking or cancellation. Keep private identifiers, passwords and pickup codes out of messages.

## Try the Vyapari Agent

Use the provider setup above and sign into [URVI](http://127.0.0.1:5173/) with an operator-created Vyapari account. Copy your account ID from [the identity endpoint](http://127.0.0.1:8000/api/auth/me). In [API docs](http://127.0.0.1:8000/docs), choose **POST /api/vyapari/agent** and **Try it out**. Enter your ID for X-URVI-Account and 1 for X-URVI-Request.

Try one JSON body at a time. The results depend on your own shop records.

| Question | Request body |
| --- | --- |
| Available and reserved DAP | `{"message":"हमार DAP स्टॉक कितना बा?"}` |
| Low-stock alerts | `{"message":"low stock alerts"}` |
| Pending bookings created today | `{"message":"आज कितनी बुकिंग आई?","status":"pending","period":"today"}` |
| Gross sales for one product | `{"message":"kitni bikri hui","product":"Urea","period":"7d"}` |

Inventory is a current snapshot. Bookings default to all creation dates and sales default to today. Use today, 7d, 30d or all for the reporting period. Counts cover all matches. Up to five packs or booking summaries appear in the response. Use the explicit filters for precise results.

This single-question endpoint is read-only. Use the conversation endpoint below or the relevant dashboard form to review changes. Always confirm booked pickups in **Bookings** to avoid duplicate entries.

## Try a conversation and confirmation

Apply `.venv/bin/alembic upgrade head` and start the API with the updated code. In [API docs](http://127.0.0.1:8000/docs), use **Conversation** with the same signed-in browser, X-URVI-Account and X-URVI-Request headers described above. Use test accounts and simulated stock. Confirmation changes real records in the connected database.

| Role | POST endpoint | Example first request |
| --- | --- | --- |
| Kisan | /api/kisan/agent/turn | `{"message":"DAP book karo","pin_code":"800001"}` |
| Vyapari | /api/vyapari/agent/turn | `{"action":"receive","product":"DAP","bags":3}` |

1. Choose a product and PIN matching your test data. For an ambiguous selection, copy a matching ID from draft.choices. Submit `{"turn_id":"<latest UUID>","target_id":"<selected UUID>"}`.
2. When stage is clarify, provide the fields in draft.missing. For example, a farmer can send `{"turn_id":"<latest UUID>","message":"दू बोरी"}`. A retailer can send `{"turn_id":"<latest UUID>","reason":"Simulated delivery"}`.
3. When stage is review, check the full draft.review, including pack, shop or booking reference, quantity, price, total and stock effect where applicable. To stop, send `{"turn_id":"<latest UUID>","decision":"discard"}`.
4. Only when ready to apply the exact review, send `{"turn_id":"<latest UUID>","decision":"confirm"}`. Verify the completed outcome in the relevant dashboard tab. After a connection error, check the dashboard before starting another action.

For follow-up questions, ask `{"message":"Urea sales"}` as a retailer, then send `{"turn_id":"<latest UUID>","period":"7d"}`. Each successful nonterminal turn returns a new ID. Use the most recent ID from the same login. Omitting it starts a new conversation and replaces the previous one on success. Other tabs sharing the login share this one conversation.

Follow-ups expire after 15 minutes of inactivity and reviews after five minutes, or earlier on session expiry or logout. A stale or expired review requires a fresh request. Plain agreement in chat cannot confirm. Keep pickup codes in **Bookings**. See [conversation actions](docs/AGENT_DESIGN.md#phase-3-step-5--conversation-actions) for all supported fields.

## Try ElevenLabs speech

Speech is optional. Enable text-to-speech and speech-to-text permissions for a backend key. Set `ELEVENLABS_API_KEY` in the ignored root .env using a private editor. Optionally set `ELEVENLABS_VOICE_ID` to a 20-character female voice ID available to your account. Both roles default to Sarah. Keep credentials out of Vite and browser requests.

Start or restart the API in the backend terminal. With a trusted, shell-compatible .env, use the following from the repository root with shell tracing off.

```sh
set -a
. ./.env
set +a
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Live requests send the supplied text or audio to ElevenLabs and may consume credits. Use short synthetic examples. Never submit credentials, pickup codes or private recordings.

1. Sign in as either role at 127.0.0.1. Open [API docs](http://127.0.0.1:8000/docs) in the same browser and get your account ID from GET /api/auth/me. In **Speech**, set X-URVI-Account to that ID and X-URVI-Request to 1 for both calls.
2. POST /api/speech/synthesize with `{"text":"नमस्ते, मैं उर्वी हूँ। आपकी कैसे मदद करूँ?"}`. Save the returned MP3.
3. POST /api/speech/transcribe with audio/mpeg selected and upload the MP3 as the raw body. Check the returned text for नमस्ते and मदद. Review the wording before sending a separate agent turn. A transcript never confirms an action.

Text and transcripts are limited to 500 characters. Use raw WAV, WebM or MP3 up to 5 MiB. The server checks container signatures. Shorten clips if conversion fails. HTTP 429 indicates the local rate limit, 502 indicates failed conversion or invalid output, and 503 indicates unavailable configuration or service. Check permissions and quota privately. Automated speech tests use synthetic fixtures and require no API key.

## Stream voice

With the same speech configuration, restart the API and Vite. Follow the [streaming guide](docs/STREAMING_VOICE.md) to try a synthetic speech round trip with either account. The WebSocket at `/api/speech/stream` supports live partial transcripts and incremental MP3 output. It requires a signed-in session and a matching origin. The browser transport is in frontend/src/voice.js. Farmers can try the [microphone and playback controls](#ask-urvi-as-a-farmer).

## Enable local speech fallback

Run `sh scripts/setup_speech.sh` on the backend Mac for optional Whisper small transcription and Lekha synthesis. The isolated worker needs a model download of about 488 MB. Restart the API after setup. ElevenLabs stays primary by default. Set `URVI_SPEECH_FALLBACK=local-only` for speech without a hosted key, or `off` to disable fallback. See [setup, verification and limits](docs/SPEECH_FALLBACK.md). Always review the transcript. The local backup frequently missed bag counts and booking words in synthetic tests.

## Check regional language handling

Run `.venv/bin/python -m scripts.evaluate_language` for six offline Hindi, Bhojpuri and Hinglish cases across both roles. The [language evaluation](docs/LANGUAGE_EVALUATION.md) includes optional live instructions, results and listening notes. The live run retained all six sets of tested business details but missed both Hinglish style expectations.

## Verify

From the repository root with the local cluster running and migrated, run the following checks.

```sh
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -s backend/tests -v
.venv/bin/alembic check
sh scripts/test_migrations.sh
cd frontend
npm test
npm run build
```

With both development servers running, run `node check-proxy.js` from frontend/ to verify accepted and rejected origins. The migration script also runs the PostgreSQL authentication, profile, inventory, booking, sales, agent, conversation and speech test suites against its disposable database.

Use `npm run preview` in frontend/ to test the built files locally with FastAPI running. Static hosting requires a separate reverse proxy for /api.

## Project guide

- [Product brief](docs/PROJECT_CONTEXT.md) and [seven-phase roadmap](docs/ROADMAP.md)
- [Architecture](docs/ARCHITECTURE.md), [agents](docs/AGENT_DESIGN.md) and [database](docs/DATABASE_SCHEMA.md)
- [Development instructions](AGENTS.md), [progress](docs/PROGRESS.md) and [decisions](docs/DECISIONS.md)

## Submission checklist

- Public GitHub repository with commit history and AGENTS.md
- [Codex Evidence Pack](docs/CODEX_EVIDENCE_PACK.md) covering development stages and models
- Verified live URL or runnable release with setup instructions
