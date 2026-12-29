"""Booking and stock invariants exercised against disposable PostgreSQL."""

import asyncio
from uuid import UUID

from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from backend.database import engine
from backend.models import BookingEvent, Role
from backend.tests.db_case import DatabaseCase
from backend.tests.integration_inventory import LIST, NEW, SHARE, SHOP, URL

BOOK = "/api/bookings"


def action(name: str, status: str = "pending", **extra) -> dict:
    return dict(confirmed=True, action=name, expected_status=status) | extra


class BookingCase(DatabaseCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.farmer = await self.client(Role.kisan)
        self.shop = await self.client(Role.vyapari)
        await self.shop.put("/api/vyapari/profile", json=dict(confirmed=True, version=0, details=SHOP))
        item = (await self.shop.post(URL, json=NEW)).json()
        self.pack = URL + "/" + item["id"]
        settings = dict(SHARE, price_inr="1300.50")
        shared = (await self.shop.patch(self.pack, json=settings)).json()
        self.request = dict(item_id=item["id"], version=shared["version"], bags=4, confirmed=True)

    async def stock(self) -> dict:
        return (await self.shop.get(URL)).json()[0]

    async def book(self, **changes) -> str:
        response = await self.farmer.post(BOOK, json={**self.request, **changes})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["status"], "pending")
        return BOOK + "/" + response.json()["id"]

    async def ready(self, path: str) -> str:
        accepted = await self.shop.patch(path, json=action("accept"))
        self.assertEqual(accepted.json()["status"], "accepted")
        result = await self.shop.patch(path, json=action("ready", "accepted", instructions="Gate 2"))
        self.assertEqual(result.json()["status"], "ready")
        self.assertNotIn("pickup_code", result.json())
        self.assertNotIn("pickup_code", (await self.shop.get(BOOK)).json()[0])
        farmer = (await self.farmer.get(BOOK)).json()[0]
        self.assertEqual(farmer["instructions"], "Gate 2")
        return farmer["pickup_code"]


class BookingTests(BookingCase):
    async def test_pickup_and_audit(self) -> None:
        path = await self.book()
        stock = await self.stock()
        self.assertEqual((stock["bags"], stock["reserved"]), (6, 4))
        await self.shop.patch(self.pack, json=dict(SHARE, version=stock["version"], price_inr="99"))
        code = await self.ready(path)
        bad = await self.shop.patch(path, json=action("collect", "ready", code="X"*12))
        self.assertEqual(bad.status_code, 409)
        self.assertEqual((await self.stock())["reserved"], 4)
        collect = action("collect", "ready", code=code)
        result = await self.shop.patch(path, json=collect)
        self.assertEqual(result.json()["total_inr"], "5202.00")
        self.assertEqual(result.json()["status"], "collected")
        self.assertNotIn(code, (await self.farmer.get(BOOK)).text)
        self.assertEqual((await self.shop.patch(path, json=collect)).status_code, 409)
        stock = await self.stock()
        self.assertEqual((stock["bags"], stock["reserved"]), (6, 0))
        with Session(engine) as db:
            statuses = db.scalars(select(BookingEvent.status).filter_by(
                booking_id=UUID(path.split("/")[-1])).order_by(BookingEvent.id))
            self.assertEqual(list(statuses), ["pending", "accepted", "ready", "collected"])

    async def test_release_and_rebook(self) -> None:
        for actor, command in [(self.shop, "reject"), (self.farmer, "cancel")]:
            path = await self.book(version=(await self.stock())["version"])
            result = await actor.patch(path, json=action(command))
            self.assertEqual(result.status_code, 200)
            self.assertEqual((await actor.patch(path, json=action(command))).status_code, 409)
            stock = await self.stock()
            self.assertEqual((stock["bags"], stock["reserved"]), (10, 0))

    async def test_access_and_transitions(self) -> None:
        path = await self.book()
        for role, command in [(Role.vyapari, "accept"), (Role.kisan, "cancel")]:
            other = await self.client(role)
            self.assertEqual((await other.get(BOOK)).json(), [])
            self.assertEqual((await other.patch(path, json=action(command))).status_code, 404)
        self.assertEqual((await self.farmer.patch(path, json=action("accept"))).status_code, 403)
        self.assertEqual((await self.shop.patch(path, json=action("cancel"))).status_code, 403)
        self.assertEqual((await self.shop.post(BOOK, json=self.request)).status_code, 403)
        self.assertEqual((await (await self.client()).get(BOOK)).status_code, 401)
        bad = await self.shop.patch(path, json=action("ready", "accepted", instructions="Gate"))
        self.assertEqual(bad.status_code, 409)
        self.assertEqual((await self.shop.patch(path, json=action("accept", confirmed=False))).status_code, 422)
        await self.shop.patch(path, json=action("accept"))
        self.assertEqual((await self.farmer.patch(path, json=action("cancel"))).status_code, 409)
        self.assertEqual((await self.farmer.patch(path, json=action("cancel", "accepted"))).status_code, 200)

    async def test_validate_and_recheck_listing(self) -> None:
        for invalid in ({"bags": 0}, {"bags": True}, {"bags": 1.5}, {"confirmed": False},
                        {"price_inr": 0}, {"farmer_id": self.farmer.headers["X-URVI-Account"]}):
            self.assertEqual((await self.farmer.post(BOOK, json={**self.request, **invalid})).status_code, 422)
        for headers in ({"Origin": "https://other"}, {"X-URVI-Account": self.shop.headers["X-URVI-Account"]}):
            self.assertEqual((await self.farmer.post(BOOK, json=self.request, headers=headers)).status_code, 403)
        for changes in ({"bags": 11}, {"version": 1}):
            self.assertEqual((await self.farmer.post(BOOK, json={**self.request, **changes})).status_code, 409)
        await self.shop.patch(self.pack, json=dict(SHARE, version=2, shared_profile_version=None))
        self.assertEqual((await self.farmer.post(BOOK, json=self.request)).status_code, 404)
        self.assertEqual((await self.stock())["reserved"], 0)

    async def test_duplicate_active(self) -> None:
        await self.book()
        retry = dict(self.request, version=(await self.stock())["version"])
        self.assertEqual((await self.farmer.post(BOOK, json=retry)).status_code, 409)
        self.assertEqual((await self.stock())["reserved"], 4)

    async def test_last_bags_and_archive(self) -> None:
        second = await self.client(Role.kisan)
        results = await asyncio.gather(*(c.post(BOOK, json=dict(self.request, bags=10))
                                         for c in (self.farmer, second)))
        self.assertEqual(sorted(r.status_code for r in results), [201, 409])
        stock = await self.stock()
        self.assertEqual((stock["bags"], stock["reserved"]), (0, 10))
        self.assertNotIn(stock["id"], (await self.farmer.get(LIST)).text)
        for change in (dict(action="archive"), dict(action="remove", bags=1, reason="Loss")):
            result = await self.shop.patch(self.pack, json=dict(change, confirmed=True, version=stock["version"]))
            self.assertEqual(result.status_code, 409)

    async def test_pickup_cancel_race(self) -> None:
        path = await self.book()
        code = await self.ready(path)
        results = await asyncio.gather(
            self.shop.patch(path, json=action("collect", "ready", code=code)),
            self.farmer.patch(path, json=action("cancel", "ready")),
        )
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        status = (await self.farmer.get(BOOK)).json()[0]["status"]
        stock = await self.stock()
        self.assertEqual(stock["reserved"], 0)
        self.assertEqual(stock["bags"], {"cancelled": 10, "collected": 6}[status])

    async def test_downgrade_refuses_active_reservations(self) -> None:
        await self.book()
        with self.assertRaises(DBAPIError) as failure:
            command.downgrade(Config("alembic.ini"), "0004")
        self.assertIn("Resolve active bookings", str(failure.exception.orig))
        self.assertEqual((await self.stock())["reserved"], 4)

    async def test_ready_cancellation_invalidates_pickup(self) -> None:
        path = await self.book()
        code = await self.ready(path)
        result = await self.farmer.patch(path, json=action("cancel", "ready"))
        self.assertEqual(result.json()["status"], "cancelled")
        self.assertNotIn(code, result.text)
        result = await self.shop.patch(path, json=action("collect", "ready", code=code))
        self.assertEqual(result.status_code, 409)
        stock = await self.stock()
        self.assertEqual((stock["bags"], stock["reserved"]), (10, 0))
