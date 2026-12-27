import asyncio
from unittest.mock import patch

from aiohttp.test_utils import AioHTTPTestCase

from engine import Engine
from server import application


class HTTPTests(AioHTTPTestCase):
    async def get_application(self):
        self.engine = Engine(":memory:", pace=0)
        return application(self.engine, offline=True)

    async def test_api_is_local_and_stops_pending_model(self):
        payload = {"scenario": "audit", "batch": "studio", "ai": True}
        self.assertEqual((await self.client.post("/api/run", json=payload)).status, 403)
        headers = {"X-Mesh": "local"}
        self.assertEqual(
            (
                await self.client.post(
                    "/api/run",
                    json=payload,
                    headers={**headers, "Origin": "http://example.invalid"},
                )
            ).status,
            403,
        )
        self.engine.available = True
        pending = asyncio.Event()

        async def waiting(*args):
            pending.set()
            await asyncio.Event().wait()

        with patch.object(self.engine, "generate", waiting):
            response = await self.client.post("/api/run", json=payload, headers=headers)
            ident = (await response.json())["id"]
            await asyncio.wait_for(pending.wait(), 2)
            await self.client.post("/api/stop", json={"id": ident}, headers=headers)
            res = await self.client.get("/api/runs/" + ident)
            self.assertEqual((await res.json())["status"], "stopped")
            self.assertTrue(self.engine.worker.cancelled())

    async def test_fallback_when_model_unreachable(self):
        with patch("engine.OLLAMA", "http://127.0.0.1:1/"):
            self.engine.available = True
            self.engine.start("audit", "studio", True)
            await self.engine.worker
        run = self.engine.current
        self.assertEqual(run["result"]["approved"], 7210)
        self.assertEqual(sum("unavailable" in e["detail"] for e in run["events"]), 3)
