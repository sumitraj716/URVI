"""Run the compiled graph through FastAPI against disposable PostgreSQL."""

import asyncio
from unittest.mock import AsyncMock, patch

from backend.llm import ProviderError, ToolCall
from backend.models import Role
from backend.tests.integration_bookings import BOOK, BookingCase
from backend.tests.integration_inventory import NEW, URL
from backend.tests.integration_profiles import FARM, FARM_URL, change

AGENT = "/api/kisan/agent"


class KisanTests(BookingCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        factory = patch("backend.agents.kisan.get_provider")
        self.call = AsyncMock()
        factory.start().return_value.tool_call = self.call
        self.addCleanup(factory.stop)

    def intent(self, label: str) -> None:
        if label == "profile":
            self.call.return_value = ToolCall(name="farm_profile", arguments={})
        else:
            name = "find_fertilizer" if label in ("availability", "book") else "farmer_bookings"
            self.call.return_value = ToolCall(name=name, arguments={"purpose": label})

    async def test_authorization_before_provider(self) -> None:
        body = {"message": "profile"}
        anonymous = await self.client()
        self.assertEqual((await anonymous.post(AGENT, json=body)).status_code, 401)
        self.assertEqual((await self.shop.post(AGENT, json=body)).status_code, 403)
        for headers in ({"X-URVI-Account": self.shop.headers["X-URVI-Account"]},
                        {"Origin": "https://other"}, {"X-URVI-Request": ""}):
            self.assertEqual((await self.farmer.post(AGENT, headers=headers, json=body)).status_code, 403)
        for bad in ({"role": "vyapari"}, {"confirmed": True}, {"message": " "},
                    {"message": "x" * 501}, {"pin_code": "000000"}, {"user_id": "other"}):
            response = await self.farmer.post(AGENT, json=body | bad)
            self.assertEqual(response.status_code, 422)
        self.call.assert_not_awaited()

    async def test_private_farm_and_concurrent_context(self) -> None:
        self.intent("profile")
        await self.farmer.put(FARM_URL, json=change(FARM))
        other = await self.client(Role.kisan)
        own, empty = await asyncio.gather(*(
            client.post(AGENT, json={"message": "मेरी फसल क्या है?"})
            for client in (self.farmer, other)
        ))
        self.assertIn(FARM["main_crop"], own.json()["reply"])
        self.assertNotIn(FARM["full_name"], own.text)
        self.assertNotIn(FARM["main_crop"], empty.text)
        self.assertEqual(own.headers["cache-control"], "no-store")
        for call in self.call.await_args_list:
            self.assertEqual(call.args[0].messages[-1].content, "मेरी फसल")

    async def test_shared_stock_pin_and_no_reservation(self) -> None:
        self.intent("book")
        private = (await self.shop.post(URL, json=dict(NEW, bag_kg="45"))).json()
        body = {"message": "हमरा DAP बुक करे के बा", "pin_code": "800001"}
        result = (await self.farmer.post(AGENT, json=body)).json()
        ids = [item["id"] for item in result["listings"]]
        self.assertTrue(ids)
        self.assertNotIn(private["id"], ids)
        self.assertIn("करीं", result["reply"])
        self.assertNotIn("reserved", result["listings"][0])
        self.assertEqual((await self.stock())["reserved"], 0)
        self.assertEqual((await self.farmer.get(BOOK)).json(), [])
        for fields in ({"pin_code": "999999"}, {"product": "urea"}):
            empty = await self.farmer.post(AGENT, json=body | fields)
            self.assertEqual(empty.json()["listings"], [])

    async def test_nearby_uses_profile_pin_or_clarifies(self) -> None:
        self.intent("availability")
        body = {"message": "पास में डीएपी कहाँ मिलेगा"}
        result = await self.farmer.post(AGENT, json=body)
        self.assertIn("PIN", result.json()["reply"])
        await self.farmer.put(FARM_URL, json=change(FARM))
        result = await self.farmer.post(AGENT, json=body)
        self.assertTrue(result.json()["listings"])
        for item in result.json()["listings"]:
            self.assertEqual(item["pin_code"], FARM["pin_code"])
            self.assertEqual(item["name"], "DAP")

    async def test_bookings_hide_pickup_secrets_and_never_cancel(self) -> None:
        path = await self.book()
        code = await self.ready(path)
        self.intent("bookings")
        body = {"message": f"booking status {code} 800001 name@example.org"}
        result = await self.farmer.post(AGENT, json=body)
        self.assertEqual(result.json()["bookings"][0]["status"], "ready")
        self.assertNotIn(code, result.text)
        self.assertNotIn("Gate 2", result.text)
        self.assertEqual(self.call.await_args.args[0].messages[-1].content, "booking status")
        other = await self.client(Role.kisan)
        self.assertEqual((await other.post(AGENT, json=body)).json()["bookings"], [])
        self.intent("cancel")
        response = await self.farmer.post(AGENT, json={"message": "cancel booking"})
        self.assertIn("confirm", response.json()["reply"])
        self.assertEqual((await self.stock())["reserved"], 4)
        self.assertEqual((await self.farmer.get(BOOK)).json()[0]["status"], "ready")

    async def test_bad_output_and_unavailable(self) -> None:
        body = {"message": "book DAP"}
        for name, args in (("shop_sales", {}), ("shop_stock", {"view": "inventory"}),
                           ("find_fertilizer", {"purpose": "book", "confirmed": True}),
                           ("farmer_bookings", {"purpose": "cancel", "farmer_id": "other"}),
                           ("farm_profile", {"sql": "invalid"}), ("reserve", {})):
            self.call.return_value = ToolCall(name=name, arguments=args)
            response = await self.farmer.post(AGENT, json=body)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(name, response.text)
        self.call.side_effect = ProviderError("timeout")
        response = await self.farmer.post(AGENT, json=body)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("timeout", response.text)
        self.assertEqual((await self.stock())["reserved"], 0)

    async def test_unknown_input_stays_local(self) -> None:
        response = await self.farmer.post(AGENT, json={"message": "नमस्ते"})
        self.assertEqual(response.json()["intent"], "help")
        self.call.assert_not_awaited()
