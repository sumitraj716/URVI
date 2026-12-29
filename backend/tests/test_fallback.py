"""No installed model, provider key or network needed."""

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from backend.local_speech import LocalSpeech
from backend.speech import ElevenLabs, SpeechError, SpeechText, SpeechUnavailable
from backend.speech_fallback import SpeechFallback, configured_speech, is_local
from backend.tests.test_speech import MP3, WAV


class FallbackTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.primary = AsyncMock()
        self.local = AsyncMock(spec=LocalSpeech)
        self.message = SpeechText(text="नमस्ते")
        self.local.transcribe.return_value = self.message
        self.local.synthesize.return_value = MP3
        self.provider = SpeechFallback(self.primary, self.local)

    def test_explicit_modes(self) -> None:
        with patch("backend.speech_fallback.installed", return_value=True), \
                patch("os.environ", {"URVI_SPEECH_FALLBACK": "auto"}):
            self.assertTrue(is_local(configured_speech()))
        with patch("backend.speech_fallback.installed", return_value=True), \
                patch("backend.speech_fallback.get_speech_provider") as hosted, \
                patch.dict("os.environ", URVI_SPEECH_FALLBACK="local-only"):
            self.assertTrue(is_local(configured_speech()))
            hosted.assert_not_called()
        with patch("backend.speech_fallback.installed", return_value=False), \
                patch("os.environ", {"URVI_SPEECH_FALLBACK": "local-only"}):
            with self.assertRaises(SpeechUnavailable):
                configured_speech()
        for mode in ("off", "auto"):
            with patch("backend.speech_fallback.installed", return_value=False), \
                    patch("os.environ", {"URVI_SPEECH_FALLBACK": mode, "ELEVENLABS_API_KEY": "test"}):
                self.assertIsInstance(configured_speech(), ElevenLabs)

    async def test_success_skips_backup(self) -> None:
        self.primary.synthesize.return_value = MP3
        self.primary.transcribe.return_value = self.message
        self.assertEqual(await self.provider.synthesize(self.message), MP3)
        self.assertEqual(await self.provider.transcribe(WAV, "audio/wav"), self.message)
        self.assertFalse(is_local(self.provider))
        self.local.transcribe.assert_not_called()
        self.local.synthesize.assert_not_called()

    async def test_timeout_or_outage_uses_local_once(self) -> None:
        self.primary.synthesize.side_effect = TimeoutError
        self.primary.transcribe.side_effect = SpeechUnavailable
        self.assertEqual(await self.provider.synthesize(self.message), MP3)
        self.assertEqual(await self.provider.transcribe(WAV, "audio/wav"), self.message)
        self.local.transcribe.assert_awaited_once_with(WAV, "audio/wav")
        self.local.synthesize.assert_awaited_once_with(self.message)
        self.assertTrue(is_local(self.provider))

    async def test_no_bypass_of_validation_or_cancellation(self) -> None:
        for exc in (SpeechError, asyncio.CancelledError):
            self.primary.transcribe.side_effect = exc
            with self.assertRaises(exc):
                await self.provider.transcribe(WAV, "audio/wav")
        self.local.transcribe.assert_not_awaited()

    async def test_no_splicing_after_first_audio(self) -> None:
        async def interrupted(message):
            yield b"started"
            raise SpeechUnavailable()

        self.primary.stream_audio = interrupted
        stream = self.provider.stream_audio(self.message)
        self.assertEqual(await anext(stream), b"started")
        with self.assertRaises(SpeechUnavailable):
            await anext(stream)
        self.local.synthesize.assert_not_awaited()

    async def test_early_failure_then_local_chunks(self) -> None:
        async def down(message):
            raise SpeechUnavailable()
            yield

        self.primary.stream_audio = down
        self.local.synthesize.return_value = MP3 * 1000
        chunks = [part async for part in self.provider.stream_audio(self.message)]
        self.assertGreater(len(chunks), 1)
        self.assertEqual(b"".join(chunks), MP3 * 1000)

    async def test_recognition_outage_preserves_complete_audio(self) -> None:
        heard = asyncio.Event()

        async def frames():
            yield b"first"
            await heard.wait()
            yield b"second"

        async def interrupted(source, partial):
            self.assertEqual(await anext(source), b"first")
            await partial(self.message)
            heard.set()
            raise SpeechUnavailable()

        self.primary.stream_text = interrupted
        partial = AsyncMock()
        async with asyncio.timeout(2):
            self.assertEqual(await self.provider.stream_text(frames(), partial), self.message)
        partial.assert_awaited_once()
        self.local.transcribe.assert_awaited_once_with(b"firstsecond", "audio/pcm")

    async def test_local_result_validation(self) -> None:
        with patch("backend.local_speech._convert", new_callable=AsyncMock) as convert:
            local = LocalSpeech()
            for value in (b"", b"abcdef123456", b"\xff", b"a" * 501):
                convert.return_value = value
                with self.assertRaises(SpeechError):
                    await local.transcribe(WAV, "audio/wav")
            with self.assertRaises(SpeechError):
                await local.synthesize(SpeechText(text="[[voice other]]"))
            with self.assertRaises(SpeechError):
                await local.synthesize(self.message)

    async def test_stream_cancel_releases_capture_without_fallback(self) -> None:
        started = asyncio.Event()
        closed = asyncio.Event()

        async def frames():
            try:
                started.set()
                yield b"audio"
                await asyncio.Event().wait()
            finally:
                closed.set()

        async def recognize(source, partial):
            async for frame in source:
                await partial(self.message)

        self.primary.stream_text = recognize
        async with asyncio.timeout(2):
            task = asyncio.create_task(self.provider.stream_text(frames(), AsyncMock()))
            await started.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertTrue(closed.is_set())
            self.local.transcribe.assert_not_called()
