# Speech fallback

ElevenLabs remains the primary speech service. Optional local processing runs on the backend Mac. It needs no hosted account or API key after setup. Both roles use the same backup voice, macOS Lekha. It sounds different from the configured ElevenLabs voice. Keep text available for corrections.

## Setup

From the repository root on macOS with the main Python 3.12 environment installed, check that Lekha is available and install the optional worker.

```sh
say -v '?' | grep Lekha
sh scripts/setup_speech.sh
```

The script creates a separate virtual environment under ignored .local/speech and installs pinned wheels from backend/requirements-speech.txt. It downloads the [multilingual Whisper small model](https://huggingface.co/ggerganov/whisper.cpp/tree/5359861c739e955e79d9a303bcbc70fb988958b1) once, about 488 MB, and verifies its SHA-256 checksum. [pywhispercpp](https://github.com/absadiki/pywhispercpp) runs CPU transcription. PyAV handles decoding and MP3 encoding. No global package or database change is needed. If Lekha is missing, local speech output is unavailable. Install the voice through macOS before using local synthesis.

Set `URVI_SPEECH_FALLBACK` in the backend environment and restart the API. A client cannot choose the provider.

| Value | Behavior |
| --- | --- |
| `auto` (default) | Try ElevenLabs first. Use the installed local worker if the key is absent or the service is unavailable. Without the worker the existing hosted behavior remains. |
| `local-only` | Use only the installed local worker for speech. Fail closed if unavailable. |
| `off` | Use only ElevenLabs. |

For a local trial without loading .env, stop the existing API and run the following from the project root.

```sh
URVI_SPEECH_FALLBACK=local-only .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Try the [file requests](../README.md#try-elevenlabs-speech) and [streaming example](STREAMING_VOICE.md) with a test account. HTTP responses using local speech include `X-URVI-Speech-Provider: local`. The socket sends `{"type":"fallback","provider":"local"}` before the first local audio chunk or the replacement final transcript. The browser client exposes `onFallback('local')`. Clear any earlier partial and show the final transcript for review.

## Limits and privacy

- Each conversion starts fresh. An unavailable key, provider quota, provider authentication failure, connection failure, timeout or upstream server error can trigger one local attempt. An authenticated user's own URVI limits still apply. Validation failures, cancellation, account mismatches and malformed results do not trigger a retry.
- Auto mode can send the original request to ElevenLabs before fallback. Select local-only to keep speech on the backend. This setting does not affect Groq or Ollama. The local worker receives no API credentials. Speech input is piped to child processes. Synthesis uses a private temporary WAV removed after conversion.
- The local backup accepts up to 30 seconds of audio. It buffers a streamed utterance in memory and returns a final result after the end marker. Local synthesis finishes before the MP3 is sent in chunks. No switch is allowed once the primary has sent audio. Stop playback on interruption.
- The primary budget with fallback installed is 12 seconds for file operations or first audio and 32 seconds for recognition on a socket. The local attempt has up to 12 seconds, with two worker slots per backend process. The 45-second socket deadline still applies. A failed local operation returns a generic error. Use text entry when speech is unavailable.
- Never send pickup codes or credentials. Check names, products, counts and actions before submitting a turn. Voice does not authorize writes.

## Verification

Run the offline unit and integration suites from the [README](../README.md#verify). For the optional real local evaluation, run `URVI_SPEECH_FALLBACK=local-only .venv/bin/python -m scripts.evaluate_language --live`. The evaluator exits nonzero if any expected field or reply style differs. See [language evaluation](LANGUAGE_EVALUATION.md) for the fixed examples.
