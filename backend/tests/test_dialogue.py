"""Offline checks of the actual LangGraph branch with a simulated text provider."""

import asyncio
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from backend.agents import dialogue
from backend.agents.conversation import Memory, Turn, _graph, route_turn
from backend.auth import Identity
from backend.llm import ChatResponse, Message, ProviderError, ToolRequest
from backend.models import Role


def response(text: str) -> ChatResponse:
    return ChatResponse(provider="groq", model="test", content=text, finish_reason="stop")


class DialogueTests(IsolatedAsyncioTestCase):
    async def test_graph_context_and_role(self) -> None:
        for role in (Role.kisan, Role.vyapari):
            actor = Identity(id=uuid4(), username="private_user", role=role)
            with patch("backend.agents.dialogue.get_provider") as provider:
                chat = provider.return_value.chat = AsyncMock(return_value=response("क्या हुआ?"))
                state = {"memory": Memory(topic="profile"), "history": ()}
                for text in ("आज मन नहीं लग रहा है।", "कल मेरी परीक्षा है।"):
                    state = await _graph.ainvoke({**state, "turn": Turn(message=text)}, context=actor)
                    self.assertEqual(state["response"].reply, "क्या हुआ?")
                    self.assertEqual(state["response"].stage, "answer")
                request = chat.await_args.args[0]
                self.assertNotIsInstance(request, ToolRequest)
                self.assertEqual([m.content for m in request.messages[1:]],
                                 ["आज मन नहीं लग रहा है।", "क्या हुआ?", "कल मेरी परीक्षा है।"])
                self.assertNotIn(actor.username, request.messages[0].content)
                provider.return_value.tool_call.assert_not_called()

    async def test_context_is_bounded_bound_to_turn_and_expires(self) -> None:
        key, turn = uuid4().bytes, uuid4()
        messages = (Message(role="user", content="hello"), Message(role="assistant", content="hi")) * 6
        dialogue.remember(key, turn, messages, 0.01)
        self.assertEqual(len(dialogue.recall(key, turn)), 8)
        self.assertFalse(dialogue.recall(key, None))
        self.assertFalse(dialogue.recall(key, uuid4()))
        self.assertFalse(dialogue.recall(uuid4().bytes, turn))
        await asyncio.sleep(0.025)
        self.assertFalse(dialogue.recall(key, turn))

    async def test_sensitive_inputs_and_unverified_advice_stay_local(self) -> None:
        with patch("backend.agents.dialogue.get_provider") as factory:
            for text in ("email me@example.test", "my password is example", "९८७६५४३२१०",
                         "कौन सी दवा डालें?", "pesticide dose"):
                answer, history = await dialogue.reply(Role.kisan, text, ())
                self.assertNotIn(text, answer)
                self.assertFalse(history)
            factory.assert_not_called()

    async def test_self_introduction_can_mention_agriculture(self) -> None:
        text = "मैं उर्वी हूँ, आपकी कृषि सहायक। बताइए, क्या पूछना है?"
        with patch("backend.agents.dialogue.get_provider") as factory:
            factory.return_value.chat = AsyncMock(return_value=response(text))
            answer, history = await dialogue.reply(Role.kisan, "तुम कौन हो?", ())
            self.assertEqual(answer, text)
            self.assertEqual(len(history), 2)

    async def test_untrusted_reply_is_never_an_action_or_memory(self) -> None:
        with patch("backend.agents.dialogue.get_provider") as factory:
            for text in ("Booking confirmed", "₹350", "दो बोरी", "private@example.test", "a " * 300):
                factory.return_value.chat = AsyncMock(return_value=response(text))
                answer, history = await dialogue.reply(Role.vyapari, "tell me more", ())
                self.assertNotEqual(answer, text)
                self.assertFalse(history)
            factory.return_value.chat = AsyncMock(side_effect=ProviderError("rate_limit"))
            answer, history = await dialogue.reply(Role.kisan, "hello", ())
            self.assertIn("try again", answer)
            self.assertFalse(history)

    def test_business_and_followups_stay_on_tools(self) -> None:
        for text in ("मेरी फसल", "Urea price", "दुकान में स्टॉक", "sales", "800001", "last 7 days"):
            self.assertEqual(route_turn({"memory": Memory(topic="availability"),
                                         "turn": Turn(message=text)}), "answer")
        for text in ("how are you", "हमरा मन नइखे लागत", "आज मन नहीं लग रहा", "ek kahani sunao"):
            self.assertEqual(route_turn({"memory": Memory(topic="profile"),
                                         "turn": Turn(message=text)}), "chat")
