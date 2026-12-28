"""Inventory integration tests on the disposable PostgreSQL cluster."""

import asyncio

from backend.models import Role
from backend.tests.db_case import DatabaseCase

URL = "/api/vyapari/inventory"
LIST = "/api/kisan/availability"
NEW = dict(name="DAP", bag_kg="50", bags=10, threshold=3, price_inr="1300.50", confirmed=True)
REMOVE = dict(action="remove", version=1, confirmed=True, bags=7, reason="Damaged")
SHOP = dict(full_name="Test Owner", shop_address="Private", district="पटना",
            pin_code="800001", shop_name="Test Agro")
SHARE = dict(action="settings", version=1, confirmed=True, threshold=2,
             price_inr=None, shared_profile_version=1)


class InventoryTests(DatabaseCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.shop = await self.client(Role.vyapari)
        response = await self.shop.post(URL, json=NEW)
        self.assertEqual(response.status_code, 201, response.text)
        self.item = response.json()
        self.path = URL + "/" + self.item["id"]

    async def test_ownership(self) -> None:
        other = await self.client(Role.vyapari)
        self.assertEqual((await other.get(URL)).json(), [])
        self.assertEqual((await other.patch(self.path, json=REMOVE)).status_code, 404)
        self.assertEqual((await other.get(self.path + "/history")).status_code, 404)
        self.assertEqual((await other.post(URL, json=NEW)).status_code, 201)
        spoof = {"X-URVI-Account": self.shop.headers["X-URVI-Account"]}
        self.assertEqual((await other.get(URL, headers=spoof)).status_code, 403)
        self.assertEqual((await self.shop.get(URL)).json(), [self.item])

    async def test_role_and_origin_checks(self) -> None:
        for role, expected in [(None, 401), (Role.kisan, 403)]:
            client = await self.client(role)
            self.assertEqual((await client.get(URL)).status_code, expected)
            self.assertEqual((await client.post(URL, json=NEW)).status_code, expected)
            self.assertEqual((await client.patch(self.path, json=REMOVE)).status_code, expected)
        self.assertEqual((await self.shop.get(LIST)).status_code, 403)
        for headers in ({"Origin": "https://elsewhere"}, {"X-URVI-Request": ""}):
            result = await self.shop.patch(self.path, headers=headers, json=REMOVE)
            self.assertEqual(result.status_code, 403)

    async def test_duplicates_and_validation(self) -> None:
        duplicate = await self.shop.post(URL, json=dict(NEW, name="  dap ", bag_kg="50.0"))
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual((await self.shop.post(URL, json=dict(NEW, bag_kg=25))).status_code, 201)
        for invalid in ({"bags": -1}, {"bags": 1.2}, {"threshold": -1}, {"bag_kg": 0},
                        {"price_inr": "5.123"}, {"confirmed": False}, {"owner_id": "other"},
                        {"name": "  "}, {"bags": True}, {"confirmed": 1}):
            self.assertEqual((await self.shop.post(URL, json={**NEW, **invalid})).status_code, 422)
        for invalid in ({"bags": 0}, {"reason": " "}, {"confirmed": False}, {"action": "sale"}):
            result = await self.shop.patch(self.path, json={**REMOVE, **invalid})
            self.assertEqual(result.status_code, 422)

    async def test_concurrent_stock_and_history(self) -> None:
        results = await asyncio.gather(*(self.shop.patch(self.path, json=REMOVE) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        self.assertTrue((await self.shop.get(URL)).json()[0]["low_stock"])
        invalid = await self.shop.patch(self.path, json=dict(REMOVE, version=2))
        self.assertEqual(invalid.status_code, 409)
        received = await self.shop.patch(self.path, json=dict(REMOVE, version=2, action="receive",
                                                             bags=6, reason="Delivery"))
        self.assertFalse(received.json()["low_stock"])
        events = (await self.shop.get(self.path + "/history")).json()
        self.assertEqual([(e["delta"], e["balance"]) for e in events], [(6, 9), (-7, 3), (10, 10)])

    async def test_visibility_and_profile_change(self) -> None:
        farmer = await self.client(Role.kisan)
        self.assertEqual((await self.shop.patch(self.path, json=SHARE)).status_code, 409)
        for version in (0, 1):
            profile = await self.shop.put("/api/vyapari/profile", json=dict(
                confirmed=True, version=version, details=SHOP))
            self.assertEqual(profile.status_code, 200)
            self.assertEqual((await farmer.get(LIST)).json(), [])
            result = await self.shop.patch(self.path, json=dict(
                SHARE, version=version+1, shared_profile_version=version+1))
            self.assertTrue(result.json()["shared"])
            listing, = (await farmer.get(LIST)).json()
            self.assertEqual(set(listing), {"id", "version", "shop_name", "district", "pin_code", "name",
                                            "bags", "bag_kg", "price_inr"})
        await self.shop.patch(self.path, json=dict(SHARE, version=3, shared_profile_version=None))
        self.assertEqual((await farmer.get(LIST)).json(), [])

    async def test_archive_restore(self) -> None:
        archive = dict(action="archive", version=1, confirmed=True)
        self.assertEqual((await self.shop.patch(self.path, json=archive)).status_code, 409)
        await self.shop.patch(self.path, json=dict(REMOVE, bags=10))
        archived = await self.shop.patch(self.path, json=dict(archive, version=2))
        self.assertTrue(archived.json()["archived"])
        result = await self.shop.patch(self.path, json=dict(REMOVE, version=3, action="receive"))
        self.assertEqual(result.status_code, 409)
        restored = await self.shop.patch(self.path, json=dict(archive, action="restore", version=3))
        self.assertFalse(restored.json()["archived"])
        self.assertEqual(restored.json()["bags"], 0)

    async def test_out_of_stock_hidden_and_unsharing(self) -> None:
        farmer = await self.client(Role.kisan)
        await self.shop.put("/api/vyapari/profile", json=dict(confirmed=True, version=0, details=SHOP))
        await self.shop.patch(self.path, json=SHARE)
        result = await self.shop.patch(self.path, json=dict(REMOVE, version=2, bags=10))
        self.assertTrue(result.json()["low_stock"])
        self.assertEqual((await farmer.get(LIST)).json(), [])
        await self.shop.patch(self.path, json=dict(REMOVE, version=3, action="receive", bags=1))
        self.assertEqual((await farmer.get(LIST)).json()[0]["bags"], 1)
        await self.shop.patch(self.path, json=dict(SHARE, version=4, shared_profile_version=None))
        self.assertEqual((await farmer.get(LIST)).json(), [])
