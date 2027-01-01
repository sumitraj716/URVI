"""Conversation isolation, review integrity and exactly-once business effects."""

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import UUID

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.auth import issue_session
from backend.auth_routes import COOKIE
from backend.database import engine
from backend.llm import ToolCall
from backend.models import Account, Conversation, Role
from backend.tests.integration_bookings import BOOK, BookingCase, action
from backend.tests.integration_sales import SALES

KISAN = "/api/kisan/agent/turn"
SHOP = "/api/vyapari/agent/turn"


def confirm(data: dict) -> dict:
    return {"turn_id": data["turn_id"], "decision": "confirm"}


class ConversationTests(BookingCase):
    async def turn(self, client: httpx.AsyncClient, **body) -> dict:
        response = await client.post(KISAN if client is self.farmer else SHOP, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    async def test_spoken_booking_variants_only_preview(self) -> None:
        for message, count in [("डी ए पी की दो बोरियाँ बुक कर दीजिए।", 2),
                               ("हमरा खातिर दू बोरी डीएपी बुक कर दीं।", 2),
                               ("DAP ki teen bori book kar do.", 3)]:
            review = await self.turn(self.farmer, message=message, target_id=self.request["item_id"])
            self.assertEqual(review["stage"], "review")
            self.assertEqual(review["draft"]["review"]["bags"], count)
            self.assertEqual((await self.stock())["reserved"], 0)
            await self.turn(self.farmer, turn_id=review["turn_id"], decision="discard")

    async def test_farmer_clarification_review_and_cancel(self) -> None:
        start = await self.turn(self.farmer, message="DAP book karo", target_id=self.request["item_id"])
        self.assertEqual(start["stage"], "clarify")
        self.assertIn("bags", start["draft"]["missing"])
        self.assertEqual((await self.farmer.post(KISAN, json=confirm(start))).status_code, 409)
        review = await self.turn(self.farmer, turn_id=start["turn_id"], message="दू बोरी")
        self.assertEqual(review["draft"]["review"]["total_inr"], "2601.00")
        self.assertNotEqual(review["turn_id"], start["turn_id"])
        self.assertEqual((await self.stock())["bags"], 10)
        saved = await self.turn(self.farmer, **confirm(review))
        self.assertEqual(saved["outcome"]["status"], "pending")
        self.assertEqual((await self.stock())["reserved"], 2)
        cancel = await self.turn(self.farmer, action="cancel", target_id=saved["outcome"]["id"])
        self.assertEqual((await self.stock())["reserved"], 2)
        done = await self.turn(self.farmer, **confirm(cancel))
        self.assertEqual(done["outcome"]["status"], "cancelled")
        self.assertEqual((await self.stock())["bags"], 10)

    async def test_retailer_booking_transitions_hide_code(self) -> None:
        target = (await self.book()).split("/")[-1]
        review = await self.turn(self.shop, action="accept", target_id=target)
        self.assertEqual((await self.shop.get(BOOK)).json()[0]["status"], "pending")
        accepted = await self.turn(self.shop, **confirm(review))
        self.assertEqual(accepted["outcome"]["status"], "accepted")
        missing = await self.turn(self.shop, action="ready", target_id=target)
        self.assertEqual(missing["draft"]["missing"], ["instructions"])
        ready = await self.turn(self.shop, turn_id=missing["turn_id"], instructions="Gate 2")
        done = await self.turn(self.shop, **confirm(ready))
        self.assertEqual(done["outcome"]["status"], "ready")
        self.assertNotIn("pickup_code", str(done))
        self.assertEqual((await self.farmer.get(BOOK)).json()[0]["instructions"], "Gate 2")

    async def test_receive_remove_and_sale(self) -> None:
        start = await self.turn(self.shop, message="receive 3 bags DAP")
        self.assertEqual(start["draft"]["missing"], ["reason"])
        review = await self.turn(self.shop, turn_id=start["turn_id"], reason="Delivery")
        self.assertEqual(review["draft"]["review"]["available_after"], 13)
        await self.turn(self.shop, **confirm(review))
        remove = await self.turn(self.shop, action="remove", bags=2, product="DAP", reason="Loss")
        await self.turn(self.shop, **confirm(remove))
        sale = await self.turn(self.shop, action="sale", bags=3, product="DAP", price_inr="99.25")
        self.assertEqual(sale["draft"]["review"]["total_inr"], "297.75")
        self.assertEqual((await self.stock())["bags"], 11)
        responses = await asyncio.gather(*(self.shop.post(SHOP, json=confirm(sale)) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        self.assertEqual((await self.stock())["bags"], 8)
        self.assertEqual((await self.shop.get(SALES)).json()["total_inr"], "297.75")

    async def test_discard_tamper_and_session_scope(self) -> None:
        review = await self.turn(self.shop, action="sale", product="DAP", bags=2)
        for extra in ({"bags": 9}, {"price_inr": "1"}, {"confirmed": True}, {"action": "receive"}):
            self.assertEqual((await self.shop.post(SHOP, json=confirm(review) | extra)).status_code, 422)
        other = await self.client(Role.vyapari)
        self.assertEqual((await other.post(SHOP, json=confirm(review))).status_code, 409)
        second = await self.client()
        second.headers["X-URVI-Account"] = self.shop.headers["X-URVI-Account"]
        with Session(engine) as db, db.begin():
            actor = db.get(Account, UUID(second.headers["X-URVI-Account"]))
            second.cookies.set(COOKIE, issue_session(db, actor, ""))
        self.assertEqual((await second.post(SHOP, json=confirm(review))).status_code, 409)
        bad = await self.shop.post(SHOP, json=dict(turn_id=review["turn_id"], message="yes"))
        self.assertEqual(bad.status_code, 409)
        discarded = await self.turn(self.shop, turn_id=review["turn_id"], decision="discard")
        self.assertEqual(discarded["stage"], "discarded")
        self.assertEqual((await self.shop.post(SHOP, json=confirm(review))).status_code, 409)
        self.assertEqual((await self.stock())["bags"], 10)

    async def test_stale_consumed_and_no_duplicate_booking(self) -> None:
        review = await self.turn(self.farmer, action="book", target_id=self.request["item_id"], bags=2)
        await self.shop.patch(self.pack, json=dict(action="receive", bags=1, reason="Delivery",
                                                  confirmed=True, version=2))
        self.assertEqual((await self.farmer.post(KISAN, json=confirm(review))).status_code, 409)
        self.assertEqual((await self.farmer.get(BOOK)).json(), [])
        with Session(engine) as db:
            self.assertIsNone(db.scalar(select(Conversation).filter_by(turn_id=UUID(review["turn_id"]))))
        path = await self.book(version=3)
        reject = await self.turn(self.shop, action="reject", target_id=path.split("/")[-1])
        await self.farmer.patch(path, json=action("cancel"))
        self.assertEqual((await self.shop.post(SHOP, json=confirm(reject))).status_code, 409)
        self.assertEqual((await self.stock())["reserved"], 0)

    async def test_expired_replaced_and_logout(self) -> None:
        old = await self.turn(self.shop, action="sale", product="DAP", bags=1)
        new = await self.turn(self.shop, action="sale", product="DAP", bags=2)
        self.assertEqual((await self.shop.post(SHOP, json=confirm(old))).status_code, 409)
        with engine.begin() as conn:
            conn.execute(update(Conversation).where(Conversation.turn_id == UUID(new["turn_id"]))
                         .values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
        self.assertEqual((await self.shop.post(SHOP, json=confirm(new))).status_code, 409)
        last = await self.turn(self.shop, action="sale", product="DAP", bags=1)
        await self.shop.post("/api/auth/logout")
        self.assertEqual((await self.shop.post(SHOP, json=confirm(last))).status_code, 401)
        with Session(engine) as db:
            self.assertIsNone(db.scalar(select(Conversation).filter_by(turn_id=UUID(last["turn_id"]))))

    async def test_guards_and_unrelated_targets(self) -> None:
        body = dict(action="sale", product="DAP", bags=2)
        self.assertEqual((await self.farmer.post(KISAN, json=body)).status_code, 403)
        self.assertEqual((await self.farmer.post(SHOP, json=body)).status_code, 403)
        for headers in ({"X-URVI-Request": ""}, {"Origin": "https://other"},
                        {"X-URVI-Account": self.farmer.headers["X-URVI-Account"]}):
            self.assertEqual((await self.shop.post(SHOP, headers=headers, json=body)).status_code, 403)
        for extra in ({"confirmed": True}, {"bags": True}, {"bags": -2}, {"code": "x"},
                      {"price_inr": -1}, {"owner_id": "x"}, {"action": "collect"}):
            self.assertEqual((await self.shop.post(SHOP, json=body | extra)).status_code, 422)
        other = await self.client(Role.vyapari)
        response = await other.post(SHOP, json=dict(body, target_id=self.request["item_id"]))
        self.assertEqual(response.status_code, 404)

    async def test_graph_followups_and_no_raw_transcript(self) -> None:
        with patch("backend.agents.kisan.get_provider") as factory:
            call = factory.return_value.tool_call = AsyncMock(
                return_value=ToolCall(name="find_fertilizer", arguments={"purpose": "availability"}))
            result = await self.turn(self.farmer, message="पास में DAP कहाँ मिलेगा")
            self.assertIn("PIN", result["reply"])
            result = await self.turn(self.farmer, turn_id=result["turn_id"], message="800001")
            self.assertTrue(result["answer"]["listings"])
            self.assertNotIn("800001", call.await_args.args[0].messages[-1].content)
        with patch("backend.agents.vyapari.get_provider") as factory:
            factory.return_value.tool_call = AsyncMock(return_value=ToolCall(name="shop_sales", arguments={}))
            result = await self.turn(self.shop, message="Urea sales random_private_text")
            result = await self.turn(self.shop, turn_id=result["turn_id"], message="last 7 days")
            self.assertEqual(result["answer"]["period"], "7d")
            with Session(engine) as db:
                state = db.scalar(select(Conversation).filter_by(turn_id=UUID(result["turn_id"]))).state
                self.assertEqual(state["fields"]["product"], "urea")
                self.assertNotIn("random_private_text", str(state))

    async def test_multiple_packs_selection_and_unpriced_sale(self) -> None:
        from backend.tests.integration_inventory import NEW, URL

        item = (await self.shop.post(URL, json=dict(NEW, bag_kg="40", price_inr=None))).json()
        choice = await self.turn(self.shop, message="record a sale DAP 2 bags")
        self.assertEqual(choice["draft"]["missing"], ["target_id"])
        self.assertEqual(len(choice["draft"]["choices"]), 2)
        missing = await self.turn(self.shop, turn_id=choice["turn_id"], target_id=item["id"])
        self.assertEqual(missing["draft"]["missing"], ["price_inr"])
        review = await self.turn(self.shop, turn_id=missing["turn_id"], price_inr="11.25")
        self.assertEqual(review["draft"]["review"]["total_inr"], "22.50")
        self.assertEqual((await self.shop.get(SALES)).json()["bags"], 0)
        await self.turn(self.shop, **confirm(review))
        self.assertEqual((await self.shop.get(SALES)).json()["bags"], 2)

    async def test_reject_releases_stock_only_once(self) -> None:
        path = await self.book()
        review = await self.turn(self.shop, action="reject", target_id=path.split("/")[-1])
        self.assertEqual((await self.stock())["bags"], 6)
        result = await self.turn(self.shop, **confirm(review))
        self.assertEqual(result["outcome"]["status"], "rejected")
        self.assertEqual((await self.shop.post(SHOP, json=confirm(review))).status_code, 409)
        self.assertEqual((await self.stock())["bags"], 10)

    async def test_racing_followups_only_one_survives(self) -> None:
        start = await self.turn(self.shop, action="sale", product="DAP")
        responses = await asyncio.gather(*(
            self.shop.post(SHOP, json=dict(turn_id=start["turn_id"], bags=n)) for n in (1, 2)))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        self.assertEqual((await self.stock())["bags"], 10)

    async def test_general_chat_context_is_scoped_and_not_persisted(self) -> None:
        from backend.llm import ChatResponse

        with patch("backend.agents.dialogue.get_provider") as provider:
            chat = provider.return_value.chat = AsyncMock(return_value=ChatResponse(
                provider="groq", model="test", content="Tell me about it.", finish_reason="stop"))
            first = await self.turn(self.farmer, message="I enjoy poetry")
            await self.turn(self.shop, message="Tell me a joke")
            self.assertEqual(len(chat.await_args.args[0].messages), 2)
            second = await self.turn(self.farmer, turn_id=first["turn_id"], message="What do I enjoy?")
            self.assertEqual(chat.await_args.args[0].messages[1].content, "I enjoy poetry")
            with Session(engine) as db:
                state = db.scalar(select(Conversation).filter_by(turn_id=UUID(second["turn_id"]))).state
                self.assertNotIn("poetry", str(state))
                self.assertNotIn("Tell me about it", str(state))
            await self.turn(self.farmer, turn_id=second["turn_id"], decision="discard")
            await self.turn(self.farmer, message="Hello again")
            self.assertEqual(len(chat.await_args.args[0].messages), 2)
            self.assertEqual((await self.stock())["reserved"], 0)
