import json
import unittest
from unittest.mock import patch

import httpx
from pydantic import SecretStr, ValidationError

from backend.speech import (
    DEFAULT_VOICE, ElevenLabs, SpeechError, SpeechText, SpeechUnavailable,
    get_speech_provider, matches_audio,
)

MP3 = b"ID3" + bytes(32)
WAV = b"RIFF" + bytes(4) + b"WAVEfmt " + bytes(16)


class SpeechTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.provider = ElevenLabs(SecretStr("synthetic-test-only"))
        self.message = SpeechText(text="नमस्ते")
        self.requests = []

        def handle(request):
            self.requests.append(request)
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply

        client = httpx.AsyncClient
        mock = patch("backend.speech.httpx.AsyncClient", side_effect=lambda **kwargs:
                     client(transport=httpx.MockTransport(handle), **kwargs))
        mock.start()
        self.addCleanup(mock.stop)

    def test_missing_or_unsafe_configuration(self):
        for key, voice in [("", DEFAULT_VOICE), ("invalid\nkey", DEFAULT_VOICE), ("test", "../path")]:
            with patch.dict("os.environ", ELEVENLABS_API_KEY=key, ELEVENLABS_VOICE_ID=voice):
                with self.assertRaises(SpeechUnavailable):
                    get_speech_provider()
        self.assertNotIn("synthetic-test-only", repr(self.provider))

    def test_validation(self):
        for value in [" ", "a" * 501, "code 0abcdef01234!", 123]:
            with self.assertRaises(ValidationError):
                SpeechText(text=value)
        self.assertTrue(matches_audio(b"\x1aE\xdf\xa3" + bytes(5) + b"webm", "audio/webm"))
        self.assertFalse(matches_audio(WAV, "audio/mpeg"))

    async def test_synthesis_contract(self):
        self.reply = httpx.Response(200, content=MP3, headers={"Content-Type": "audio/mpeg"})
        self.assertEqual(await self.provider.synthesize(self.message), MP3)
        request, = self.requests
        self.assertEqual(request.method, "POST")
        self.assertEqual(str(request.url), "https://api.elevenlabs.io/v1/text-to-speech/"
                         + DEFAULT_VOICE + "?output_format=mp3_44100_128")
        self.assertTrue(request.headers["xi-api-key"] == "synthetic-test-only")
        self.assertEqual(json.loads(request.content),
                         {"model_id": "eleven_multilingual_v2", "text": "नमस्ते",
                          "voice_settings": {"speed": 0.93, "stability": 0.55,
                                             "similarity_boost": 0.75, "style": 0.0}})

    async def test_transcription_contract(self):
        self.reply = httpx.Response(200, json={"text": " नमस्ते ", "words": [{"extra": 1}]})
        self.assertEqual(await self.provider.transcribe(WAV, "audio/wav"), self.message)
        request, = self.requests
        self.assertEqual(str(request.url), "https://api.elevenlabs.io/v1/speech-to-text")
        for part in [b"scribe_v2", b"speech.wav", b"audio/wav", WAV]:
            self.assertIn(part, request.content)

    async def test_bad_transcripts(self):
        for data in [{}, {"text": " "}, {"text": "abcdef012345"}, {"text": "a" * 501}]:
            self.reply = httpx.Response(200, json=data)
            with self.assertRaises(SpeechError):
                await self.provider.transcribe(WAV, "audio/wav")

    async def test_no_redirect_retry_or_upstream_error_detail(self):
        for reply in [httpx.ReadTimeout("private"), httpx.Response(302, headers={
            "Location": "https://example.invalid/"}), httpx.Response(401, text="private"),
            httpx.Response(429), httpx.Response(500), httpx.Response(200, json={}),
            httpx.Response(200, content=b"bad", headers={"content-type": "audio/mpeg"}),
            httpx.Response(200, content=MP3 * 2, headers={"content-type": "audio/mpeg"})]:
            self.requests.clear()
            self.reply = reply
            with patch("backend.speech.MAX_AUDIO", len(MP3)), self.assertRaises(SpeechError) as caught:
                await self.provider.synthesize(self.message)
            self.assertNotIn("private", str(caught.exception))
            self.assertEqual(len(self.requests), 1)

    async def test_only_availability_failures_qualify_for_fallback(self):
        for status in (401, 402, 403, 408, 429, 500, 502, 503, 504):
            self.reply = httpx.Response(status)
            with self.assertRaises(SpeechUnavailable):
                await self.provider.synthesize(self.message)
        for status in (302, 400, 413, 422):
            self.reply = httpx.Response(status)
            with self.assertRaises(SpeechError) as error:
                await self.provider.synthesize(self.message)
            self.assertNotIsInstance(error.exception, SpeechUnavailable)
