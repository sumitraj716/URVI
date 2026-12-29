"""Offline regional speech fixtures, local interpretation and reply checks."""

from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException

from backend.agents import kisan_intent, vyapari_intent
from backend.agents.actions import Preview
from backend.agents.conversation import Memory, Turn, details, prepare
from backend.agents.language import bag_counts, style
from backend.auth import Identity
from backend.models import Role
from backend.speech import SpeechText
from scripts.evaluate_language import CASES, differences


class LanguageTests(IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.farmer = Identity(id=uuid4(), username="example", role=Role.kisan)

    def test_fixed_speech_corpus(self) -> None:
        self.assertEqual({(case.role, case.style) for case in CASES},
                         {(role, lang) for role in Role for lang in ("hindi", "bhojpuri", "hinglish")})
        for case in CASES:
            with self.subTest(role=case.role, style=case.style):
                self.assertEqual(differences(case, SpeechText(text=case.phrase).text), [])

    def test_detects_changed_meaning(self) -> None:
        self.assertEqual(differences(CASES[0], "यूरिया की तीन बोरी बुक करें।"), ["product", "bags"])
        self.assertEqual(differences(CASES[3], "यूरिया का स्टॉक"), ["period", "sales_word"])
        self.assertIn("action", differences(CASES[1], "हमरा दू बोरी यूरिया चाहीं।"))

    def test_acronyms_and_privacy(self) -> None:
        for module in (kisan_intent, vyapari_intent):
            for phrase, expected in [("डी.ए.पी.", "डीएपी"), ("एन पी के", "एनपीके"),
                                     ("D A P", "dap"), ("N.P.K.", "npk")]:
                self.assertEqual(module.topic_words(f"private_name {phrase} 800001"), [expected])
            self.assertEqual(module.topic_words("embeddedDAP xD A PZ"), [])

    def test_follow_up_counts(self) -> None:
        for text, count in [("दू बोरी चाहीं।", 2), ("२ बोरियां", 2), ("पाँच बैग", 5),
                            ("teen bori chahiye", 3), ("two bags", 2), ("चार बोरी", 4)]:
            state = Memory(topic="availability")
            details(state, Turn(message=text), self.farmer)
            self.assertEqual((state.fields.action, state.fields.bags), ("book", count))
        for text in ("हाँ", "हां जी", "confirm", "दो बोरी का दाम?", "800001"):
            state = Memory(topic="availability")
            details(state, Turn(message=text), self.farmer)
            self.assertIsNone(state.fields.action)

    def test_ambiguous_counts(self) -> None:
        for text in ("book 2 or 3 bags", "बुक दो या तीन बोरी", "book 2-3 bags",
                     "book ० बोरी", "बुक दू बोरी और तीन बोरी"):
            with self.subTest(text=text), self.assertRaises(HTTPException):
                details(Memory(), Turn(message=text), self.farmer)
        self.assertEqual(bag_counts("book 1.5 bags"), [])

    def test_style_and_empty_results_for_both_roles(self) -> None:
        for role, module in [(Role.kisan, kisan_intent), (Role.vyapari, vyapari_intent)]:
            user = self.farmer.model_copy(update={"role": role})
            for message, expected, fragment in [
                ("रउआ लगे यूरिया बा?", "bhojpuri", "ना मिलल"),
                ("DAP का स्टॉक है?", "hindi", "नहीं मिला"),
                ("DAP available hai?", "hinglish", "nahi mila"),
            ]:
                self.assertEqual(style(message, module.topic_words(message)), expected)
                state = Memory(language=expected)
                with patch("backend.agents.conversation.preview", return_value=Preview()):
                    reply = prepare(user, state)
                self.assertEqual(reply.stage, "clarify")
                self.assertIn(fragment, reply.reply)
                self.assertLess(len(reply.reply), 100)
