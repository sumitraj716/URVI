"""Local parsing, privacy and permission boundaries."""

from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException

from backend.agents.vyapari import ShopQuestion, ask
from backend.agents.vyapari_intent import reporting_period, topic_words
from backend.auth import Identity
from backend.models import Role


class VyapariTests(IsolatedAsyncioTestCase):
    def test_filter_topics_and_dates(self) -> None:
        self.assertEqual(topic_words("आज बिक्री 999999 EXTRA AABBCCDDEEFF"), ["आज", "बिक्री"])
        for text, period in (("आज booking", "today"), ("पिछले 7 दिन", "7d"),
                             ("last 30 days", "30d"), ("अब तक", "all"), ("stock", None)):
            self.assertEqual(reporting_period(text), period)

    async def test_kisan_blocked_inside_graph_boundary(self) -> None:
        actor = Identity(id=uuid4(), username="example", role=Role.kisan)
        with self.assertRaises(HTTPException) as error:
            await ask(actor, ShopQuestion(message="sales"))
        self.assertEqual(error.exception.status_code, 403)

    async def test_unknown_and_advice_stay_local(self) -> None:
        actor = Identity(id=uuid4(), username="example", role=Role.vyapari)
        with patch("backend.agents.vyapari.get_provider") as provider:
            for message in ("नमस्ते", "हमरा यूरिया के मात्रा बताओ", "yesterday sales", "last 15 days sales"):
                result = await ask(actor, ShopQuestion(message=message))
                self.assertEqual(result.intent, "help")
            provider.assert_not_called()
