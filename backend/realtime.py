"""ElevenLabs realtime transcription for one manually ended utterance."""

import asyncio
import base64
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable

from pydantic import SecretStr
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import WebSocketException

from backend.speech import SpeechError, SpeechText, SpeechUnavailable

URL = ("wss://api.elevenlabs.io/v1/speech-to-text/realtime"
       "?model_id=scribe_v2_realtime&audio_format=pcm_16000&commit_strategy=manual")
# Avoid wire-level debug logging of credentials, audio and transcripts.
_quiet = logging.Logger("urvi.realtime", level=logging.CRITICAL)
_quiet.disabled = True


class DirectConnection(connect):
    def process_redirect(self, exc: Exception) -> Exception:
        return exc


async def _event(ws: ClientConnection) -> dict:
    event = json.loads(await ws.recv())
    if not isinstance(event, dict):
        raise SpeechError()
    return event


async def _upload(ws: ClientConnection, frames: AsyncIterator[bytes], ended: asyncio.Event) -> None:
    # Keep one frame so the final commit always carries real audio.
    async def send(frame: bytes, last: bool) -> None:
        await ws.send(json.dumps({
            "message_type": "input_audio_chunk", "sample_rate": 16000,
            "audio_base_64": base64.b64encode(frame).decode("ascii"), "commit": last,
        }))

    previous = None
    async for frame in frames:
        if previous is not None:
            await send(previous, False)
        previous = frame
    if previous is None:
        raise SpeechError()
    ended.set()
    await send(previous, True)


async def _listen(ws: ClientConnection, ended: asyncio.Event,
                  partial: Callable[[SpeechText], Awaitable[None]]) -> SpeechText:
    while True:
        event = await _event(ws)
        kind = event.get("message_type")
        if kind in ("auth_error", "quota_exceeded", "rate_limited", "queue_overflow",
                    "resource_exhausted", "transcriber_error", "session_time_limit_exceeded"):
            raise SpeechUnavailable()
        if kind == "warning":
            continue
        if kind not in ("partial_transcript", "committed_transcript"):
            raise SpeechError()
        if kind == "partial_transcript" and event.get("text") == "":
            continue
        message = SpeechText(text=event.get("text"))
        if kind == "committed_transcript":
            if not ended.is_set():
                raise SpeechError()
            return message
        await partial(message)


async def recognize(key: SecretStr, frames: AsyncIterator[bytes],
                    partial: Callable[[SpeechText], Awaitable[None]]) -> SpeechText:
    try:
        async with DirectConnection(
            URL, additional_headers={"xi-api-key": key.get_secret_value()},
            logger=_quiet, proxy=None, compression=None, open_timeout=8,
            close_timeout=2, max_size=64 * 1024, max_queue=4,
        ) as ws:
            if (await _event(ws)).get("message_type") != "session_started":
                raise SpeechUnavailable()
            ended = asyncio.Event()
            sender = asyncio.create_task(_upload(ws, frames, ended))
            listener = asyncio.create_task(_listen(ws, ended, partial))
            try:
                _, result = await asyncio.gather(sender, listener)
                return result
            finally:
                sender.cancel()
                listener.cancel()
                await asyncio.gather(sender, listener, return_exceptions=True)
    except (WebSocketException, OSError, TimeoutError):
        raise SpeechUnavailable() from None
    except (ValueError, RecursionError):
        raise SpeechError() from None
