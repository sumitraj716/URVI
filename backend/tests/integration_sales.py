"""Exercise sales and their inventory effects on disposable PostgreSQL."""

import asyncio
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import update

from backend.database import engine
from backend.models import Role, Sale
from backend.sales import IST
from backend.tests.integration_bookings import BOOK, BookingCase, action
from backend.tests.integration_inventory import SHARE

SALES = "/api/vyapari/sales"


class SalesTests(BookingCase):
    async def report(self, period: str = "all") -> dict:
        response = await self.shop.get(SALES, params={"period": period})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def test_walk_in_and_replay(self) -> None:
        sale = dict(self.request, price_inr="123.45")
        result = await self.shop.post(SALES, json=sale)
        self.assertEqual(result.status_code, 201, result.text)
        self.assertIsNone(result.json()["booking_id"])
        self.assertEqual(result.json()["total_inr"], "493.80")
        self.assertEqual((await self.shop.post(SALES, json=sale)).status_code, 409)
        self.assertEqual((await self.stock())["bags"], 6)
        report = await self.report()
        self.assertEqual(report["sales"], [result.json()])
        self.assertEqual(report["total_inr"], "493.80")
        event = (await self.shop.get(self.pack + "/history")).json()[0]
        self.assertEqual((event["action"], event["delta"]), ("sale", -4))

    async def test_only_owning_shop_can_sell_or_report(self) -> None:
        sale = dict(self.request, price_inr="25")
        for client, status in [(self.farmer, 403), (await self.client(), 401)]:
            self.assertEqual((await client.get(SALES)).status_code, status)
            self.assertEqual((await client.post(SALES, json=sale)).status_code, status)
        other = await self.client(Role.vyapari)
        self.assertEqual((await other.post(SALES, json=sale)).status_code, 404)
        for headers in ({"X-URVI-Account": other.headers["X-URVI-Account"]},
                        {"Origin": "https://other"}, {"X-URVI-Request": ""}):
            self.assertEqual((await self.shop.post(SALES, json=sale, headers=headers)).status_code, 403)
        self.assertEqual((await self.shop.post(SALES, json=sale)).status_code, 201)
        self.assertEqual((await other.get(SALES)).json()["sales"], [])

    async def test_invalid_sales_leave_no_changes(self) -> None:
        sale = dict(self.request, price_inr="25")
        for bad in ({"confirmed": False}, {"bags": True}, {"bags": 0}, {"bags": 1.5},
                    {"price_inr": None}, {"price_inr": "0.001"}, {"price_inr": -1},
                    {"total_inr": "1"}, {"booking_id": self.request["item_id"]}):
            result = await self.shop.post(SALES, json={**sale, **bad})
            self.assertEqual(result.status_code, 422, bad)
        self.assertEqual((await self.shop.get(SALES + "?period=invalid")).status_code, 422)
        self.assertEqual((await self.stock())["version"], 2)
        self.assertEqual((await self.report())["total_inr"], "0.00")

    async def test_reserved_bags_and_concurrent_sales(self) -> None:
        await self.book(bags=6)
        sale = dict(self.request, price_inr="100", version=3)
        self.assertEqual((await self.shop.post(SALES, json=dict(sale, bags=5))).status_code, 409)
        results = await asyncio.gather(*(self.shop.post(SALES, json=sale) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results), [201, 409])
        stock = await self.stock()
        self.assertEqual((stock["bags"], stock["reserved"]), (0, 6))
        self.assertEqual((await self.report())["bags"], 4)

    async def test_collection_keeps_original_price_and_counts_once(self) -> None:
        path = await self.book()
        code = await self.ready(path)
        await self.shop.patch(self.pack, json=dict(SHARE, version=3, price_inr="99"))
        collect = action("collect", "ready", code=code)
        for bad in (dict(collect, price_inr="99"), dict(collect, code="X"*12)):
            self.assertEqual((await self.shop.patch(path, json=bad)).status_code, 409)
        self.assertEqual((await self.report())["sales"], [])
        self.assertEqual((await self.stock())["reserved"], 4)
        self.assertEqual((await self.shop.patch(path, json=collect)).status_code, 200)
        self.assertEqual((await self.shop.patch(path, json=collect)).status_code, 409)
        sale, = (await self.report())["sales"]
        self.assertEqual(sale["booking_id"], path.split("/")[-1])
        self.assertEqual(sale["total_inr"], "5202.00")
        self.assertEqual((await self.stock())["bags"], 6)
        self.assertNotIn("pickup_code", sale)

    async def test_unpriced_collection_requires_agreed_price(self) -> None:
        await self.shop.patch(self.pack, json=dict(SHARE, version=2))
        path = await self.book(version=3)
        code = await self.ready(path)
        collect = action("collect", "ready", code=code)
        self.assertEqual((await self.shop.patch(path, json=collect)).status_code, 422)
        self.assertEqual((await self.stock())["reserved"], 4)
        self.assertEqual((await self.report())["bags"], 0)
        response = await self.shop.patch(path, json=dict(collect, price_inr="25.75"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual((await self.report())["total_inr"], "103.00")
        self.assertEqual((await self.farmer.get(BOOK)).json()[0]["total_inr"], "103.00")

    async def test_ist_calendar_windows(self) -> None:
        midnight = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
        for i, days in enumerate([0, 1, 6, 7, 29, 30]):
            sale = dict(self.request, bags=1, price_inr="10.25", version=2+i)
            result = await self.shop.post(SALES, json=sale)
            with engine.begin() as conn:
                conn.execute(update(Sale).where(Sale.id == UUID(result.json()["id"]))
                             .values(sold_at=midnight - timedelta(days=days)))
        for key, count in [("today", 1), ("7d", 3), ("30d", 5), ("all", 6)]:
            summary = await self.report(key)
            self.assertEqual(summary["bags"], count)
            self.assertEqual(summary["total_inr"], f"{10.25 * count:.2f}")
