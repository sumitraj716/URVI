"""Run via scripts/test_migrations.sh against its disposable database."""

import os
import secrets
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.auth import digest
from backend.auth_routes import COOKIE, _attempts
from backend.create_vyapari import main as provision
from backend.database import engine
from backend.main import app
from backend.models import Account, LoginSession, Role


class AuthenticationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.assertTrue(engine.url.database.startswith("urvi_test_"))
        self.assertEqual(engine.url.database, os.environ["URVI_TEST_DB"])
        _attempts.clear()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://test",
            headers={"X-URVI-Request": "1", "Origin": "https://test"},
        )
        self.addAsyncCleanup(self.client.aclose)
        self.data = {"username": secrets.token_hex(6), "password": secrets.token_urlsafe()}

    async def register(self) -> dict:
        response = await self.client.post("/api/auth/register", json=self.data)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["cache-control"], "no-store")
        for flag in ("httponly", "secure", "samesite=strict", "path=/api"):
            self.assertIn(flag, response.headers["set-cookie"].lower())
        self.assertEqual(set(response.json()), {"id", "username", "role"})
        return response.json()

    async def test_anonymous_and_forged_identity(self) -> None:
        self.client.cookies.set(COOKIE, secrets.token_urlsafe())
        for path in ("auth", "kisan", "vyapari"):
            result = await self.client.get(f"/api/{path}/me", headers={"X-Role": path})
            self.assertEqual(result.status_code, 401)

    async def test_registration_and_isolation(self) -> None:
        bad = {**self.data, "role": "vyapari"}
        self.assertEqual((await self.client.post("/api/auth/register", json=bad)).status_code, 422)
        user = await self.register()
        self.assertEqual(user["role"], "kisan")
        self.assertEqual((await self.client.get("/api/kisan/me")).json(), user)
        self.assertEqual((await self.client.get("/api/vyapari/me")).status_code, 403)
        self.data["username"] = self.data["username"].upper()
        duplicate = await self.client.post("/api/auth/register", json=self.data)
        self.assertEqual(duplicate.status_code, 409)
        with Session(engine) as db:
            row = db.scalar(select(Account).filter_by(username=user["username"]))
            self.assertTrue(row.password_hash.startswith("$argon2id$"))
            token = self.client.cookies[COOKIE]
            self.assertEqual(db.get(LoginSession, digest(token)).account_id, row.id)

    async def test_switch_to_provisioned_retailer(self) -> None:
        farmer = await self.register()
        old = self.client.cookies[COOKIE]
        self.data["username"] = secrets.token_hex(6)
        with patch("builtins.input", return_value=self.data["username"]), patch(
            "backend.create_vyapari.getpass", return_value=self.data["password"]
        ):
            provision()
        result = await self.client.post("/api/auth/login", json=self.data)
        self.assertEqual(result.json()["role"], "vyapari")
        self.assertNotEqual(self.client.cookies[COOKIE], old)
        self.assertEqual((await self.client.get("/api/kisan/me")).status_code, 403)
        current = await self.client.get("/api/vyapari/me", params={"id": farmer["id"]})
        self.assertEqual(current.json(), result.json())
        self.client.cookies.clear()
        self.client.cookies.set(COOKIE, old)
        self.assertEqual((await self.client.get("/api/auth/me")).status_code, 401)

    async def test_failed_login_and_logout(self) -> None:
        await self.register()
        token = self.client.cookies[COOKIE]
        for _ in range(2):
            result = await self.client.post("/api/auth/logout")
            self.assertEqual(result.status_code, 204)
            self.assertNotIn(COOKIE, self.client.cookies)
        self.client.cookies.set(COOKIE, token)
        self.assertEqual((await self.client.get("/api/auth/me")).status_code, 401)
        for key in ("password", "username"):
            result = await self.client.post("/api/auth/login", json={
                **self.data, key: secrets.token_hex(10),
            })
            self.assertEqual(result.status_code, 401)
            self.assertEqual(result.json(), {"detail": "Invalid username or password"})

    async def test_role_and_active_status_are_fresh(self) -> None:
        await self.register()
        with Session(engine) as db, db.begin():
            db.execute(update(Account).filter_by(username=self.data["username"]).values(role=Role.vyapari))
        self.assertEqual((await self.client.get("/api/kisan/me")).status_code, 403)
        with Session(engine) as db, db.begin():
            db.execute(update(Account).filter_by(username=self.data["username"]).values(active=False))
        self.assertEqual((await self.client.get("/api/auth/me")).status_code, 401)
        self.assertEqual((await self.client.post("/api/auth/login", json=self.data)).status_code, 401)

    async def test_expired_session(self) -> None:
        await self.register()
        with Session(engine) as db, db.begin():
            db.execute(update(LoginSession).filter_by(
                token_digest=digest(self.client.cookies[COOKIE])
            ).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
        self.assertEqual((await self.client.get("/api/auth/me")).status_code, 401)

    async def test_write_guard_and_error_redaction(self) -> None:
        for headers in ({"Origin": "https://other.example"}, {"X-URVI-Request": ""}):
            result = await self.client.post("/api/auth/register", headers=headers, json=self.data)
            self.assertEqual(result.status_code, 403)
        self.data["password"] = secrets.token_hex(4)
        result = await self.client.post("/api/auth/register", json=self.data)
        self.assertEqual(result.status_code, 422)
        self.assertNotIn(self.data["password"], result.text)

    async def test_throttling(self) -> None:
        with patch("backend.auth_routes.monotonic", return_value=100):
            for _ in range(20):
                await self.client.post("/api/auth/login", json={})
            result = await self.client.post("/api/auth/login", json=self.data)
            self.assertEqual(result.status_code, 429)
        with patch("backend.auth_routes.monotonic", return_value=161):
            result = await self.client.post("/api/auth/login", json=self.data)
            self.assertEqual(result.status_code, 401)

    async def test_separate_farmers_have_independent_sessions(self) -> None:
        first = await self.register()
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://test",
            headers={"X-URVI-Request": "1"},
        ) as other:
            result = await other.post("/api/auth/register", json={
                "username": secrets.token_hex(6), "password": secrets.token_urlsafe(),
            })
            second = result.json()
            self.assertNotEqual(first["id"], second["id"])
            result = await other.get("/api/kisan/me", params={"id": first["id"]})
            self.assertEqual(result.json(), second)
            await other.post("/api/auth/logout")
        self.assertEqual((await self.client.get("/api/auth/me")).json(), first)
