"""Real retailer graph and PostgreSQL with controlled tool proposals."""

import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import UUID

from sqlalchemy import update

from backend.database import engine
from backend.llm import ProviderError, ToolCall
from backend.models import Booking, Role, Sale
from backend.sales import IST
from backend.tests.integration_bookings import BookingCase
from backend.tests.integration_inventory import NEW, URL
from backend.tests.integration_sales import SALES

AGENT = "/api/vyapari/agent"


class ShopAgentTests(BookingCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        factory = patch("backend.agents.vyapari.get_provider")
        self.call = AsyncMock()
        factory.start().return_value.tool_call = self.call
        self.addCleanup(factory.stop)

    def intent(self, label: str) -> None:
        if label in ("inventory", "low_stock"):
            self.call.return_value = ToolCall(name="shop_stock", arguments={"view": label})
        else:
            self.call.return_value = ToolCall(name="shop_" + label, arguments={})

    async def query(self, text: str, **fields) -> dict:
        response = await self.shop.post(AGENT, json={"message": text, **fields})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        return response.json()

    async def test_identity_and_validation_precede_inference(self) -> None:
        body = {"message": "sales"}
        self.assertEqual((await (await self.client()).post(AGENT, json=body)).status_code, 401)
        self.assertEqual((await self.farmer.post(AGENT, json=body)).status_code, 403)
        for headers in ({"X-URVI-Account": self.farmer.headers["X-URVI-Account"]},
                        {"Origin": "https://other"}, {"X-URVI-Request": ""}):
            self.assertEqual((await self.shop.post(AGENT, json=body, headers=headers)).status_code, 403)
        for bad in ({"role": "vyapari"}, {"confirmed": True}, {"message": " "}, {"message": "x"*501},
                    {"owner_id": "another"}, {"period": "forever"}, {"status": "invalid"}):
            self.assertEqual((await self.shop.post(AGENT, json=body | bad)).status_code, 422)
        self.call.assert_not_awaited()

    async def test_private_stock_concurrent_shop_isolation(self) -> None:
        other = await self.client(Role.vyapari)
        await other.post(URL, json=dict(NEW, name="Other private pack", bags=99))
        await self.shop.post(URL, json=dict(NEW, name="Urea", bags=3))
        self.intent("inventory")
        own, foreign = await asyncio.gather(
            self.query("stock"), other.post(AGENT, json={"message": "inventory"}))
        self.assertEqual((own["count"], own["bags"]), (2, 13))
        self.assertEqual(foreign.json()["bags"], 99)
        self.assertNotIn("Other private pack", str(own))
        self.assertEqual((await self.query("यूरिया स्टॉक"))["bags"], 3)
        self.assertEqual((await self.query("stock", product="NPK"))["count"], 0)

    async def test_archived_excluded_and_totals_include_unshown_packs(self) -> None:
        empty = (await self.shop.post(URL, json=dict(NEW, name="Old pack", bags=0))).json()
        archived = await self.shop.patch(URL + "/" + empty["id"], json={
            "action": "archive", "version": 1, "confirmed": True,
        })
        self.assertEqual(archived.status_code, 200)
        self.intent("low_stock")
        self.assertEqual((await self.query("low stock"))["count"], 0)
        for i in range(5):
            created = await self.shop.post(URL, json=dict(NEW, name=f"Pack {i}"))
            self.assertEqual(created.status_code, 201)
        self.intent("inventory")
        report = await self.query("inventory")
        self.assertEqual((report["count"], report["bags"], len(report["inventory"])), (6, 60, 5))

    async def test_reserved_and_threshold_no_adjustment(self) -> None:
        await self.book(bags=8)
        self.intent("low_stock")
        report = await self.query("हमार कम स्टॉक दिखाओ")
        self.assertEqual((report["bags"], report["reserved"]), (2, 8))
        self.assertIn("बा", report["reply"])
        self.assertTrue(report["inventory"][0]["low_stock"])
        self.intent("inventory")
        await self.query("remove DAP stock")
        self.assertEqual((await self.stock())["bags"], 2)

    async def test_pending_and_ready_no_transition_or_pickup_data(self) -> None:
        path = await self.book()
        self.intent("bookings")
        result = await self.query("आज pending booking accept करो")
        self.assertEqual((result["period"], result["count"]), ("today", 1))
        self.assertEqual(result["bookings"][0]["status"], "pending")
        other = await self.client(Role.vyapari)
        self.assertEqual((await other.post(AGENT, json={"message": "bookings"})).json()["count"], 0)
        code = await self.ready(path)
        self.assertEqual((await self.query("pending bookings"))["count"], 0)
        result = await self.query(f"pickup {code} 123456", status="ready")
        self.assertEqual(result["count"], 1)
        for secret in (code, "Gate 2", "farmer_id", "instructions", "pickup_code"):
            self.assertNotIn(secret, str(result))
        self.assertEqual(self.call.await_args.args[0].messages[-1].content, "pickup")
        self.assertEqual((await self.stock())["reserved"], 4)

    async def test_periods_and_sales_no_duplicate_writes(self) -> None:
        path = await self.book(bags=1)
        sale = await self.shop.post(SALES, json=dict(self.request, version=3, bags=2, price_inr="123.45"))
        self.assertEqual(sale.status_code, 201)
        yesterday = datetime.now(IST) - timedelta(days=1)
        with engine.begin() as conn:
            conn.execute(update(Sale).where(Sale.id == UUID(sale.json()["id"])).values(sold_at=yesterday))
            conn.execute(update(Booking).where(Booking.id == UUID(path.split("/")[-1])).values(created_at=yesterday))
        self.intent("bookings")
        self.assertEqual((await self.query("आज बुकिंग"))["count"], 0)
        self.assertEqual((await self.query("bookings", period="7d"))["count"], 1)
        self.intent("sales")
        self.assertEqual((await self.query("record sale"))["total_inr"], "0.00")
        result = await self.query("DAP sales last 7 days")
        self.assertEqual((result["count"], result["bags"], result["total_inr"]), (1, 2, "246.90"))
        self.assertEqual((await self.query("sales", period="all", product="Urea"))["count"], 0)
        self.assertEqual((await self.stock())["bags"], 7)
        other = await self.client(Role.vyapari)
        self.assertEqual((await other.post(AGENT, json={"message": "sales all time"})).json()["count"], 0)

    async def test_malformed_and_failed_tool_calls(self) -> None:
        for name, args in (("farm_profile", {}), ("farmer_bookings", {"purpose": "bookings"}),
                           ("shop_sales", {"owner_id": "other"}), ("shop_stock", {"view": "delete"}),
                           ("shop_bookings", {"confirmed": True}), ("record_sale", {})):
            self.call.return_value = ToolCall(name=name, arguments=args)
            result = await self.shop.post(AGENT, json={"message": "sales"})
            self.assertEqual(result.status_code, 503)
            self.assertNotIn(name, result.text)
        self.call.side_effect = ProviderError("timeout")
        result = await self.shop.post(AGENT, json={"message": "sales"})
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("timeout", result.text)
