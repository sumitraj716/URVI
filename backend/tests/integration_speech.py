from unittest.mock import AsyncMock, patch
from uuid import uuid4

from backend.models import Role
from backend.speech import SpeechError, SpeechProvider, SpeechText, SpeechUnavailable
from backend.speech_fallback import SpeechFallback
from backend.speech_routes import _recent
from backend.tests.db_case import DatabaseCase
from backend.tests.test_speech import MP3, WAV

TTS = "/api/speech/synthesize"
STT = "/api/speech/transcribe"


class SpeechRoutes(DatabaseCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        _recent.clear()
        self.provider = AsyncMock(spec=SpeechProvider)
        self.provider.synthesize.return_value = MP3
        self.provider.transcribe.return_value = SpeechText(text="हाँ")
        mock = patch("backend.speech_routes.get_speech_provider", return_value=self.provider)
        self.factory = mock.start()
        self.addCleanup(mock.stop)

    async def test_roles_and_no_store(self):
        for role in (Role.kisan, Role.vyapari):
            client = await self.client(role)
            audio = await client.post(TTS, json={"text": "नमस्ते"})
            self.assertEqual(audio.status_code, 200)
            self.assertEqual(audio.headers["content-type"], "audio/mpeg")
            self.assertEqual(audio.content, MP3)
            result = await client.post(STT, content=WAV, headers={"content-type": "audio/wav"})
            self.assertEqual(result.json(), {"text": "हाँ"})
            for response in (audio, result):
                self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_access_guards(self):
        client = await self.client()
        self.assertEqual((await client.post(STT)).status_code, 401)
        client = await self.client(Role.kisan)
        for headers in [{"Origin": "https://other"}, {"X-URVI-Request": ""},
                        {"X-URVI-Account": str(uuid4())}]:
            for url in [STT, TTS]:
                response = await client.post(url, headers=headers, json={"text": "test"})
                self.assertEqual(response.status_code, 403)
        self.factory.assert_not_called()

    async def test_invalid_payloads(self):
        client = await self.client(Role.vyapari)
        for payload in [{"text": "abcdef123456"}, {"text": "hello", "voice_id": "custom"}]:
            response = await client.post(TTS, json=payload)
            self.assertEqual(response.status_code, 422)
            self.assertNotIn(payload["text"], response.text)
        with patch("backend.speech_routes.MAX_AUDIO", len(WAV)):
            for media, body, status in [("audio/wav", WAV + b"x", 413),
                                        ("text/plain", WAV, 415), ("audio/wav", b"", 422),
                                        ("audio/webm", WAV, 422)]:
                response = await client.post(STT, content=body, headers={"content-type": media})
                self.assertEqual(response.status_code, status)
        self.provider.transcribe.assert_not_awaited()
        self.provider.synthesize.assert_not_awaited()

    async def test_safe_errors(self):
        client = await self.client(Role.kisan)
        for error, status in [(SpeechUnavailable, 503), (SpeechError, 502)]:
            self.provider.synthesize.side_effect = error("private")
            response = await client.post(TTS, json={"text": "test"})
            self.assertEqual(response.status_code, status)
            self.assertNotIn("private", response.text)

    async def test_shared_budget(self):
        client = await self.client(Role.kisan)
        for _ in range(10):
            self.assertEqual((await client.post(TTS, json={"text": "test"})).status_code, 200)
        self.assertEqual((await client.post(STT)).status_code, 429)
        other = await self.client(Role.vyapari)
        self.assertEqual((await other.post(TTS, json={"text": "test"})).status_code, 200)

    async def test_unavailable_primary_and_failed_backup(self):
        local = AsyncMock()
        local.synthesize.return_value = MP3
        local.transcribe.return_value = SpeechText(text="दू बोरी")
        self.provider.synthesize.side_effect = SpeechUnavailable()
        self.provider.transcribe.side_effect = SpeechUnavailable()
        self.factory.side_effect = lambda: SpeechFallback(self.provider, local)
        client = await self.client(Role.kisan)
        audio = await client.post(TTS, json={"text": "नमस्ते"})
        transcript = await client.post(STT, content=WAV, headers={"content-type": "audio/wav"})
        for response in (audio, transcript):
            self.assertEqual(response.headers["x-urvi-speech-provider"], "local")
            self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(audio.content, MP3)
        self.assertEqual(transcript.json(), {"text": "दू बोरी"})
        local.synthesize.side_effect = SpeechUnavailable("private")
        failed = await client.post(TTS, json={"text": "hello"})
        self.assertEqual(failed.status_code, 503)
        self.assertNotIn("private", failed.text)
