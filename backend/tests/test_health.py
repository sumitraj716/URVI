import unittest
from unittest.mock import patch

import httpx

from backend.main import app


class HealthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_health_response(self) -> None:
        response = await self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"service": "urvi-api", "status": "ok"})

    async def test_health_is_read_only(self) -> None:
        response = await self.client.post("/api/health")
        self.assertEqual(response.status_code, 405)

    async def test_unavailable_database_does_not_break_liveness(self) -> None:
        with patch("backend.main.database_ready", return_value=False):
            response = await self.client.get("/api/ready")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"detail": "Database not ready"})
            self.assertEqual((await self.client.get("/api/health")).status_code, 200)

    async def test_ready(self) -> None:
        with patch("backend.main.database_ready", return_value=True):
            response = await self.client.get("/api/ready")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"service": "urvi-api", "status": "ok"})
