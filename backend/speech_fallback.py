"""Request-scoped failover. Never resend speech to a second hosted provider."""

import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import aclosing
from typing import Protocol

from backend.local_speech import LocalSpeech, installed
from backend.speech import SpeechProvider, SpeechText, SpeechUnavailable, get_speech_provider

MAX_PCM = 30 * 16000 * 2
PRIMARY_SECONDS = 12


class Backup(Protocol):
    async def synthesize(self, message: SpeechText) -> bytes: ...
    async def transcribe(self, audio: bytes, media: str) -> SpeechText: ...


class SpeechFallback:
    def __init__(self, primary: SpeechProvider | None, local: Backup):
        self.primary = primary
        self.local = local
        self.using_local = primary is None

    async def synthesize(self, message: SpeechText) -> bytes:
        if self.primary:
            try:
                async with asyncio.timeout(PRIMARY_SECONDS):
                    return await self.primary.synthesize(message)
            except (SpeechUnavailable, TimeoutError):
                self.using_local = True
        return await self.local.synthesize(message)

    async def transcribe(self, audio: bytes, media: str) -> SpeechText:
        if self.primary:
            try:
                async with asyncio.timeout(PRIMARY_SECONDS):
                    return await self.primary.transcribe(audio, media)
            except (SpeechUnavailable, TimeoutError):
                self.using_local = True
        return await self.local.transcribe(audio, media)

    async def stream_audio(self, message: SpeechText) -> AsyncIterator[bytes]:
        if self.primary:
            async with aclosing(self.primary.stream_audio(message)) as chunks:
                try:
                    async with asyncio.timeout(PRIMARY_SECONDS):
                        first = await anext(chunks)
                except (SpeechUnavailable, TimeoutError, StopAsyncIteration):
                    self.using_local = True
                else:
                    # After playback starts, switching voices would repeat speech.
                    yield first
                    async for chunk in chunks:
                        yield chunk
                    return
        audio = await self.local.synthesize(message)
        for offset in range(0, len(audio), 16384):
            yield audio[offset:offset + 16384]

    async def stream_text(self, frames: AsyncIterator[bytes],
                          partial: Callable[[SpeechText], Awaitable[None]]) -> SpeechText:
        # Keep capture independent of the provider. A failed connection can
        # cancel its reader while the speaker is still sending frames.
        pcm = bytearray()
        changed = asyncio.Event()

        async def capture() -> None:
            try:
                async for frame in frames:
                    if len(pcm) + len(frame) > MAX_PCM:
                        raise SpeechUnavailable()
                    pcm.extend(frame)
                    changed.set()
            finally:
                changed.set()

        async def feed() -> AsyncIterator[bytes]:
            offset = 0
            while True:
                if offset < len(pcm):
                    part = bytes(pcm[offset:offset + 16000])
                    offset += len(part)
                    yield part
                elif reader.done():
                    reader.result()
                    return
                else:
                    changed.clear()
                    await changed.wait()

        reader = asyncio.create_task(capture())
        try:
            if self.primary:
                try:
                    async with asyncio.timeout(32):
                        return await self.primary.stream_text(feed(), partial)
                except (SpeechUnavailable, TimeoutError):
                    self.using_local = True
            await reader
            return await self.local.transcribe(bytes(pcm), "audio/pcm")
        finally:
            reader.cancel()
            await asyncio.gather(reader, return_exceptions=True)


def configured_speech() -> SpeechProvider:
    mode = os.getenv("URVI_SPEECH_FALLBACK", "auto").strip().lower()
    if mode == "off" or (mode == "auto" and not installed()):
        return get_speech_provider()
    if mode not in ("auto", "local-only") or not installed():
        raise SpeechUnavailable()
    primary = None
    if mode == "auto":
        try:
            primary = get_speech_provider()
        except SpeechUnavailable:
            pass
    return SpeechFallback(primary, LocalSpeech())


def is_local(provider: SpeechProvider) -> bool:
    return isinstance(provider, SpeechFallback) and provider.using_local
