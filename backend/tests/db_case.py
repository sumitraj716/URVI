import os
import secrets
import unittest

import httpx
from sqlalchemy.orm import Session

from backend.auth import Credentials, create_account
from backend.auth_routes import _attempts
from backend.database import engine
from backend.main import app
from backend.models import Role

class DatabaseCase(unittest.IsolatedAsyncioTestCase):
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
