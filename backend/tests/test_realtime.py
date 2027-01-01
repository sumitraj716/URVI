"""Offline streaming protocol and lifecycle checks."""

import asyncio
import base64
import json
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

import httpx
from pydantic import SecretStr

from backend.realtime import DirectConnection
from backend.speech import ElevenLabs, SpeechError, SpeechText
from backend.tests.test_speech import MP3


class Audio(httpx.AsyncByteStream):
    def __init__(self) -> None:
        self.closed = False
        self.resume = asyncio.Event()

    async def __aiter__(self):
        yield MP3[:2]
        yield MP3[2:]
        await self.resume.wait()
        yield b"remaining"

    async def aclose(self):
        self.closed = True


class RealtimeTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.provider = ElevenLabs(SecretStr("synthetic-only"))

    async def test_incremental_mp3_and_interruption(self) -> None:
        for interrupt in [True, False]:
            audio = Audio()

            def respond(request):
                self.assertTrue(request.url.path.endswith("/stream"))
                self.assertTrue(request.headers["xi-api-key"] == "synthetic-only")
                payload = json.loads(request.content)
                self.assertEqual(payload["text"], "नमस्ते")
                self.assertEqual(payload["voice_settings"]["speed"], 0.93)
                self.assertEqual(payload["voice_settings"]["stability"], 0.55)
                return httpx.Response(200, stream=audio, headers={"content-type": "audio/mpeg"})

            client = httpx.AsyncClient
            with patch("backend.speech.httpx.AsyncClient", side_effect=lambda **kw:
                       client(transport=httpx.MockTransport(respond), **kw)):
                chunks = self.provider.stream_audio(SpeechText(text="नमस्ते"))
                async with asyncio.timeout(2):
                    self.assertEqual(await anext(chunks), MP3)
                    if not interrupt:
                        audio.resume.set()
                        self.assertEqual([part async for part in chunks], [b"remaining"])
                    await chunks.aclose()
                self.assertTrue(audio.closed)

    async def test_partial_before_end_and_manual_commit(self) -> None:
        ready = asyncio.Event()
        started = asyncio.Event()
        committed = asyncio.Event()
        sent = []

        async def frames():
            yield b"first"
            yield b"second"
            await ready.wait()

        async def partial(message):
            self.assertEqual(message.text, "दू")
            ready.set()

        async def send(raw):
            event = json.loads(raw)
            sent.append((base64.b64decode(event["audio_base_64"]), event["commit"]))
            (committed if event["commit"] else started).set()

        async def recv():
            if ws.recv.await_count == 1:
                return '{"message_type":"session_started"}'
            if ws.recv.await_count == 2:
                await started.wait()
                return '{"message_type":"partial_transcript","text":"दू"}'
            await committed.wait()
            return '{"message_type":"committed_transcript","text":"दू बोरी","private":"ignored"}'

        with patch("backend.realtime.DirectConnection") as connect:
            ws = connect.return_value.__aenter__.return_value
            ws.recv = AsyncMock(side_effect=recv)
            ws.send = AsyncMock(side_effect=send)
            async with asyncio.timeout(2):
                result = await self.provider.stream_text(frames(), partial)
            self.assertEqual(result.text, "दू बोरी")
            self.assertEqual(sent, [(b"first", False), (b"second", True)])
            self.assertNotIn("synthetic-only", connect.call_args.args[0])
            connect.return_value.__aexit__.assert_awaited_once()

    async def test_reject_invalid_provider_events_and_cancel_upload(self) -> None:
        for event in ["invalid", '{"message_type":"error","error":"private"}',
                      '{"message_type":"committed_transcript","text":"early"}',
                      '{"message_type":"partial_transcript","text":"abcdef012345"}']:
            async def frames():
                yield b"first"
                await asyncio.Event().wait()

            with patch("backend.realtime.DirectConnection") as connect:
                ws = connect.return_value.__aenter__.return_value
                ws.recv = AsyncMock(side_effect=['{"message_type":"session_started"}', event])
                output = AsyncMock()
                async with asyncio.timeout(2):
                    with self.assertRaises(SpeechError) as caught:
                        await self.provider.stream_text(frames(), output)
                self.assertNotIn("private", str(caught.exception))
                output.assert_not_awaited()

    async def test_no_redirect(self) -> None:
        exc = OSError()
        self.assertIs(DirectConnection("wss://example.invalid").process_redirect(exc), exc)

    async def test_realtime_quota_is_an_availability_error(self) -> None:
        from backend.speech import SpeechUnavailable

        async def frames():
            yield b"first"
            await asyncio.Event().wait()

        with patch("backend.realtime.DirectConnection") as connect:
            ws = connect.return_value.__aenter__.return_value
            ws.recv = AsyncMock(side_effect=['{"message_type":"session_started"}',
                                             '{"message_type":"quota_exceeded"}'])
            async with asyncio.timeout(2):
                with self.assertRaises(SpeechUnavailable):
                    await self.provider.stream_text(frames(), AsyncMock())
