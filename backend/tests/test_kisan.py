"""Offline checks for farmer language handling and graph safety."""

from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException

from backend.agents.kisan import Question, ask
from backend.agents.kisan_intent import topic_words
from backend.agents.language import style
from backend.auth import Identity
from backend.models import Role


class IntentTests(IsolatedAsyncioTestCase):
    def test_local_language_and_topic_filter(self) -> None:
        for text, expected, language in [
            ("हमरा यूरिया चाहीं।", ["हमरा", "यूरिया", "चाहीं"], "bhojpuri"),
            ("मेरी फसल।", ["मेरी", "फसल"], "hindi"),
            ("DAP stock 800001 A1B2C3D4E5F6", ["dap", "stock"], "hinglish"),
        ]:
            words = topic_words(text)
            self.assertEqual(words, expected)
            self.assertEqual(style(text, words), language)

    async def test_retailer_blocked_even_without_router(self) -> None:
        actor = Identity(id=uuid4(), username="example", role=Role.vyapari)
        with self.assertRaises(HTTPException) as exc:
            await ask(actor, Question(message="profile"))
        self.assertEqual(exc.exception.status_code, 403)

    async def test_no_unverified_dosage_advice(self) -> None:
        actor = Identity(id=uuid4(), username="example", role=Role.kisan)
        with patch("backend.agents.kisan.get_provider") as factory:
            answer = await ask(actor, Question(message="यूरिया कितनी डालें?"))
            self.assertEqual(answer.intent, "help")
            self.assertIn("कृषि विशेषज्ञ", answer.reply)
            factory.assert_not_called()
