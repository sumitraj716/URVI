"""Exercise both profile types in the disposable migration test database."""

import asyncio
import os
import secrets
import unittest

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth import Credentials, create_account
from backend.auth_routes import _attempts
from backend.database import engine
from backend.main import app
from backend.models import Account, FarmerProfile, ProfileEvent, Role

COMMON = {"full_name": "सीमा देवी", "district": "पटना", "pin_code": "800001"}
FARM = dict(COMMON, village="बिहटा", main_crop="गेहूँ", area_acres="2.125")
SHOP = dict(COMMON, shop_name="Example Agro", shop_address="Demo road")
FARM_URL = "/api/kisan/profile"
SHOP_URL = "/api/vyapari/profile"


def change(details: dict, version: int = 0) -> dict:
    return {"version": version, "confirmed": True, "details": details}


class ProfileTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.assertTrue(engine.url.database.startswith("urvi_test_"))
        self.assertEqual(engine.url.database, os.environ["URVI_TEST_DB"])
        _attempts.clear()

    async def client(self, role: Role | None = None) -> httpx.AsyncClient:
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://test",
            headers={"X-URVI-Request": "1", "Origin": "https://test"},
        )
        self.addAsyncCleanup(client.aclose)
        if role:
            data = dict(username=secrets.token_hex(6), password=secrets.token_urlsafe())
            with Session(engine) as db, db.begin():
                create_account(db, Credentials(**data), role)
            login = await client.post("/api/auth/login", json=data)
            client.headers["X-URVI-Account"] = login.json()["id"]
        return client

    async def test_create_read_edit_and_isolate_both_roles(self) -> None:
        for role, path, details in ((Role.kisan, FARM_URL, FARM), (Role.vyapari, SHOP_URL, SHOP)):
            first = await self.client(role)
            second = await self.client(role)
            self.assertIsNone((await first.get(path)).json())
            result = await first.put(path, json=change(details))
            self.assertEqual(result.json(), {"version": 1, "details": details})
            self.assertEqual(result.headers["cache-control"], "no-store")
            owner = first.headers["X-URVI-Account"]
            self.assertIsNone((await second.get(path, params={"account_id": owner})).json())
            other = dict(details, full_name="Other")
            self.assertEqual((await second.put(path, json=change(other))).status_code, 200)
            headers = {"X-URVI-Account": owner}
            self.assertEqual((await second.get(path, headers=headers)).status_code, 403)
            denied = await second.put(path, headers=headers, json=change(details, 1))
            self.assertEqual(denied.status_code, 403)
            edited = dict(details, district="गया")
            saved = await first.put(path, json=change(edited, 1))
            self.assertEqual(saved.json()["version"], 2)
            self.assertEqual((await first.get(path)).json()["details"], edited)
            self.assertEqual((await second.get(path)).json()["details"], other)

    async def test_role_and_session_checks(self) -> None:
        for role, path, details, status in (
            (None, FARM_URL, FARM, 401), (None, SHOP_URL, SHOP, 401),
            (Role.kisan, SHOP_URL, SHOP, 403), (Role.vyapari, FARM_URL, FARM, 403),
        ):
            client = await self.client(role)
            self.assertEqual((await client.get(path)).status_code, status)
            self.assertEqual((await client.put(path, json=change(details))).status_code, status)

    async def test_validation_and_confirmation(self) -> None:
        client = await self.client(Role.kisan)
        for invalid in ({"pin_code": "000000"}, {"full_name": "   "}, {"district": "a\x00b"},
                        {"area_acres": "-1"}, {"area_acres": "0.0011"}, {"village": "x"*101},
                        {"account_id": client.headers["X-URVI-Account"]}, {"shop_name": "x"}):
            result = await client.put(FARM_URL, json=change({**FARM, **invalid}))
            self.assertEqual(result.status_code, 422, invalid)
            self.assertNotIn(FARM["main_crop"], result.text)
        for confirmed in (False, 1, "true", None):
            result = await client.put(FARM_URL, json=dict(change(FARM), confirmed=confirmed))
            self.assertEqual(result.status_code, 422)
        result = await client.put(FARM_URL, json=change(FARM), headers={"Origin": "https://other"})
        self.assertEqual(result.status_code, 403)
        self.assertIsNone((await client.get(FARM_URL)).json())
        retailer = await self.client(Role.vyapari)
        result = await retailer.put(SHOP_URL, json=change(dict(SHOP, shop_name=" ")))
        self.assertEqual(result.status_code, 422)

    async def test_concurrent_saves_audit_and_cascade(self) -> None:
        client = await self.client(Role.kisan)
        for version in [0, 1]:
            results = await asyncio.gather(*(
                client.put(FARM_URL, json=change(dict(FARM, area_acres=area), version))
                for area in (None, "4.5")
            ))
            self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        owner = client.headers["X-URVI-Account"]
        with Session(engine) as db, db.begin():
            events = select(ProfileEvent.version).filter_by(account_id=owner)
            self.assertEqual(sorted(db.scalars(events)), [1, 2])
            db.delete(db.get(Account, owner))
        with Session(engine) as db:
            self.assertIsNone(db.get(FarmerProfile, owner))
            self.assertIsNone(db.scalar(events))
