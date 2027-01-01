"""Short speech conversions. No session or agent state."""

import asyncio
import os
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import aclosing
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator

DEFAULT_VOICE = "EXAVITQu4vr4xnSDxMaL"  # Sarah, shared by both roles
MAX_AUDIO = 5 * 1024 * 1024
FORMATS = {"audio/wav": "wav", "audio/webm": "webm", "audio/mpeg": "mp3"}


class SpeechError(Exception):
    """Safe failure boundary for upstream and configuration errors."""


class SpeechUnavailable(SpeechError):
    pass


class SpeechText(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=500, strict=True)

    @field_validator("text")
    @classmethod
    def exclude_pickup_codes(cls, text: str) -> str:
        if re.search(r"(?<![0-9a-zA-Z])[A-Fa-f0-9]{12}(?![0-9a-zA-Z])", text):
            raise ValueError("Private pickup code")
        return text


class SpeechProvider(Protocol):
    def stream_audio(self, message: SpeechText) -> AsyncIterator[bytes]: ...
    async def stream_text(self, frames: AsyncIterator[bytes],
                          partial: Callable[[SpeechText], Awaitable[None]]) -> SpeechText: ...
    async def transcribe(self, audio: bytes, media: str) -> SpeechText: ...
    async def synthesize(self, message: SpeechText) -> bytes: ...


def matches_audio(audio: bytes, media: str) -> bool:
    """Check container signatures before forwarding or returning audio."""
    if len(audio) <= 12:
        return False
    if media == "audio/wav":
        return audio.startswith(b"RIFF") and audio[8:12] == b"WAVE"
    if media == "audio/webm":
        return audio.startswith(b"\x1aE\xdf\xa3") and b"webm" in audio[:256]
    if media == "audio/mpeg":
        return audio.startswith((b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xe3"))
    return False


def _speech_payload(message: SpeechText) -> dict[str, Any]:
    """Use the same gentle delivery for streamed and whole-file speech."""
    return {
        "model_id": "eleven_multilingual_v2",
        "text": message.text,
        "voice_settings": {
            "speed": 0.93,
            "stability": 0.55,
            "similarity_boost": 0.75,
            "style": 0.0,
        },
    }


class ElevenLabs:
    def __init__(self, key: SecretStr, voice: str = DEFAULT_VOICE) -> None:
        if not re.fullmatch(r"[!-~]+", key.get_secret_value()) or not re.fullmatch(
            r"[A-Za-z0-9]{20}", voice
        ):
            raise SpeechUnavailable()
        self._key = key
        self._voice = voice

    async def _chunks(self, path: str, accept: str, limit: int,
                      **kwargs: Any) -> AsyncIterator[bytes]:
        headers = {"xi-api-key": self._key.get_secret_value(), "Accept": accept}
        try:
            async with asyncio.timeout(45), httpx.AsyncClient(
                base_url="https://api.elevenlabs.io/v1/", headers=headers,
                timeout=40, trust_env=False, follow_redirects=False,
            ) as client:
                async with client.stream("POST", path, **kwargs) as response:
                    if response.status_code in (401, 402, 403, 408, 429) or response.is_server_error:
                        raise SpeechUnavailable()
                    media = response.headers.get("content-type", "").split(";")[0].lower()
                    if response.status_code != 200 or media != accept:
                        raise SpeechError()
                    size = 0
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > limit:
                            raise SpeechError()
                        yield chunk
        except (httpx.HTTPError, TimeoutError):
            raise SpeechUnavailable() from None

    async def _post(self, path: str, accept: str, limit: int, **kwargs: Any) -> bytes:
        return b"".join([part async for part in self._chunks(path, accept, limit, **kwargs)])

    async def stream_text(self, frames: AsyncIterator[bytes],
                          partial: Callable[[SpeechText], Awaitable[None]]) -> SpeechText:
        from backend.realtime import recognize

        return await recognize(self._key, frames, partial)

    async def stream_audio(self, message: SpeechText) -> AsyncIterator[bytes]:
        chunks = self._chunks(
            f"text-to-speech/{self._voice}/stream", "audio/mpeg", MAX_AUDIO,
            params={"output_format": "mp3_44100_128"},
            json=_speech_payload(message),
        )
        async with aclosing(chunks):
            prefix = bytearray()
            async for part in chunks:
                prefix.extend(part)
                if len(prefix) > 12:
                    break
            if not matches_audio(prefix, "audio/mpeg"):
                raise SpeechError()
            yield bytes(prefix)
            async for part in chunks:
                yield part

    async def synthesize(self, message: SpeechText) -> bytes:
        audio = await self._post(
            f"text-to-speech/{self._voice}", "audio/mpeg", MAX_AUDIO,
            params={"output_format": "mp3_44100_128"},
            json=_speech_payload(message),
        )
        if not matches_audio(audio, "audio/mpeg"):
            raise SpeechError()
        return audio

    async def transcribe(self, audio: bytes, media: str) -> SpeechText:
        body = await self._post(
            "speech-to-text", "application/json", 512 * 1024,
            data={"model_id": "scribe_v2", "tag_audio_events": "false"},
            files={"file": (f"speech.{FORMATS[media]}", audio, media)},
        )
        try:
            return SpeechText.model_validate_json(body, extra="ignore")
        except ValidationError:
            raise SpeechError() from None


def get_speech_provider() -> SpeechProvider:
    return ElevenLabs(
        SecretStr(os.getenv("ELEVENLABS_API_KEY", "")),
        os.getenv("ELEVENLABS_VOICE_ID", DEFAULT_VOICE),
    )
