import unittest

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
