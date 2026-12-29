"""Streaming API with real sessions, synthetic audio and no external calls."""

import asyncio
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.auth_routes import COOKIE
from backend.main import app
from backend.models import Role
from backend.speech import SpeechError, SpeechText
from backend.speech_fallback import SpeechFallback
from backend.speech_routes import _recent
from backend.tests.db_case import DatabaseCase
from backend.tests.test_speech import MP3
from backend.voice_routes import _active

URL = "/api/speech/stream"
PCM = bytes(3200)


class FakeStream:
    async def stream_text(self, frames, partial):
        async for frame in frames:
            await partial(SpeechText(text="दू"))
        return SpeechText(text="दू बोरी")

    async def stream_audio(self, message):
        if message.text == "error":
            raise SpeechError("private")
        yield MP3
        yield b"more"


class VoiceTests(DatabaseCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        _recent.clear()
        mock = patch("backend.speech_routes.get_speech_provider", return_value=FakeStream())
        self.factory = mock.start()
        self.addCleanup(mock.stop)

    async def signed(self, role=Role.kisan):
        user = await self.client(role)
        ws = TestClient(app, headers={"origin": "http://testserver"},
                        cookies={COOKIE: user.cookies[COOKIE]})
        self.addCleanup(ws.close)
        return ws, {"account_id": user.headers["X-URVI-Account"], "type": "transcribe"}, user

    async def test_stream_both_roles(self):
        for role in Role:
            client, start, _ = await self.signed(role)
            with client.websocket_connect(URL) as ws:
                ws.send_json(start)
                self.assertEqual(ws.receive_json(), {"type": "ready"})
                ws.send_bytes(PCM)
                self.assertEqual(ws.receive_json(), {"type": "partial", "text": "दू"})
                ws.send_text("end")
                self.assertEqual(ws.receive_json(), {"type": "final", "text": "दू बोरी"})
                self.assertEqual(ws.receive()["code"], 1000)
            with client.websocket_connect(URL) as ws:
                ws.send_json(dict(start, type="synthesize", text="hello"))
                self.assertEqual(ws.receive_json(), {"type": "ready"})
                self.assertEqual(ws.receive_bytes(), MP3)
                self.assertEqual(ws.receive_bytes(), b"more")
                self.assertEqual(ws.receive_json(), {"type": "done"})
                self.assertEqual(ws.receive()["code"], 1000)

    async def test_authentication_and_origin(self):
        client, start, user = await self.signed()
        with self.assertRaises(WebSocketDisconnect):
            with client.websocket_connect(URL, headers={"origin": "http://other"}):
                self.fail("Cross-origin socket")
        for bad in [dict(start, account_id=str(uuid4())), dict(start, decision="confirm"),
                    dict(start, type="synthesize", text="abcdef012345"), dict(start, voice="other")]:
            with client.websocket_connect(URL) as ws:
                ws.send_json(bad)
                self.assertEqual(ws.receive()["code"], 1008)
        await user.post("/api/auth/logout")
        with self.assertRaises(WebSocketDisconnect):
            with client.websocket_connect(URL):
                self.fail("Revoked session")
        self.factory.assert_not_called()

    async def test_revocation_during_recognition(self):
        client, start, user = await self.signed()
        with client.websocket_connect(URL) as ws:
            ws.send_json(start)
            ws.receive_json()
            ws.send_bytes(PCM)
            ws.receive_json()
            await user.post("/api/auth/logout")
            ws.send_text("end")
            self.assertEqual(ws.receive()["code"], 1008)

    async def test_logout_stops_idle_stream(self):
        client, start, user = await self.signed()
        with client.websocket_connect(URL) as ws:
            ws.send_json(start)
            self.assertEqual(ws.receive_json(), {"type": "ready"})
            await user.post("/api/auth/logout")
            self.assertEqual(ws.receive()["code"], 1008)
        self.assertFalse(_active)

    async def test_malformed_or_oversized_audio(self):
        client, start, _ = await self.signed()
        for content in (b"", bytes(641), bytes(16002), "end", "confirm"):
            with client.websocket_connect(URL) as ws:
                ws.send_json(start)
                ws.receive_json()
                if isinstance(content, bytes):
                    ws.send_bytes(content)
                else:
                    ws.send_text(content)
                self.assertEqual(ws.receive()["code"], 1008)
        with patch("backend.voice_routes.MAX_PCM", 640), client.websocket_connect(URL) as ws:
            ws.send_json(start)
            ws.receive_json()
            ws.send_bytes(PCM)
            self.assertEqual(ws.receive()["code"], 1008)

    async def test_interruption_and_single_stream(self):
        client, start, _ = await self.signed()
        with client.websocket_connect(URL) as ws:
            ws.send_json(start)
            ws.receive_json()
            with client.websocket_connect(URL) as other:
                other.send_json(start)
                self.assertEqual(other.receive()["code"], 1013)
            # Give the ASGI handler time to process disconnect before the test
            # client cancels its own portal and all remaining tasks.
            ws.close()
            async with asyncio.timeout(2):
                while _active:
                    await asyncio.sleep(0.01)
        self.assertFalse(_active)
        with client.websocket_connect(URL) as ws:
            ws.send_json(dict(start, type="synthesize", text="error"))
            ws.receive_json()
            self.assertEqual(ws.receive()["code"], 1011)
        self.assertFalse(_active)

    async def test_local_stream_events_and_account_limits(self):
        local = AsyncMock()
        local.synthesize.return_value = MP3
        local.transcribe.return_value = SpeechText(text="दू बोरी")
        self.factory.side_effect = lambda: SpeechFallback(None, local)
        for role in Role:
            client, start, _ = await self.signed(role)
            with client.websocket_connect(URL) as ws:
                ws.send_json(start)
                self.assertEqual(ws.receive_json(), {"type": "ready"})
                ws.send_bytes(PCM)
                ws.send_text("end")
                self.assertEqual(ws.receive_json(), {"type": "fallback", "provider": "local"})
                self.assertEqual(ws.receive_json(), {"type": "final", "text": "दू बोरी"})
                self.assertEqual(ws.receive()["code"], 1000)
            with client.websocket_connect(URL) as ws:
                ws.send_json(dict(start, type="synthesize", text="hello"))
                self.assertEqual(ws.receive_json(), {"type": "ready"})
                self.assertEqual(ws.receive_json(), {"type": "fallback", "provider": "local"})
                self.assertEqual(ws.receive_bytes(), MP3)
                self.assertEqual(ws.receive_json(), {"type": "done"})
                self.assertEqual(ws.receive()["code"], 1000)
        self.assertEqual(len(_recent), 4)
