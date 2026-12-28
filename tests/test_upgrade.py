import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import Engine
from policy import preview
from safety import suite
from verify import verify_audit


class UpgradeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.net = Engine(":memory:", 0)
        self.addCleanup(self.net.db.close)

    async def run_task(self, scenario="audit", batch="studio", **options):
        self.net.start(scenario, batch, False, options)
        await asyncio.wait_for(self.net.worker, 1)
        return self.net.current

    async def pending(self):
        for _ in range(100):
            if self.net.current["pending"]:
                return self.net.current["pending"]
            await asyncio.sleep(0)
        self.fail("Expected request")

    async def test_safety_dashboard(self):
        rows = await suite()
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(r["passed"] for r in rows), rows)

    async def test_history_survives_restart(self):
        with tempfile.TemporaryDirectory() as home:
            db = Path(home) / "test.sqlite3"
            net = Engine(db, 0)
            try:
                net.configure("Atlas", "offline")
                net.configure("Pixel", "revoke", "report")
                net.start("audit", "travel", False)
                await net.worker
            finally:
                net.db.close()
            reopened = Engine(db, 0)
            try:
                self.assertFalse(reopened.agents["Atlas"].online)
                self.assertFalse(reopened.agents["Pixel"].allows("report"))
                self.assertTrue(verify_audit(reopened.history[0]))
                self.assertEqual(reopened.agents["Nova"].score, 87)
                reopened.start("audit", "travel", False)
                await reopened.worker
                self.assertEqual(reopened.current["credits"], [])
            finally:
                reopened.db.close()

    async def test_stale_approval_and_stop(self):
        net = self.net
        ident = net.start("audit", "studio", False, {"approval": True})
        proposal = await self.pending()
        net.control(ident, "reject", proposal["token"])
        await self.pending()
        with self.assertRaises(ValueError):
            net.control(ident, "approve", proposal["token"])
        net.stop()
        await asyncio.gather(net.worker, return_exceptions=True)
        self.assertIsNone(net.current["pending"])
        self.assertEqual(net.current["team"], [])

    async def test_substitutes_and_missing_route(self):
        for name in ("Scout", "Atlas", "Echo"):
            self.net.configure(name, "offline")
        run = await self.run_task()
        self.assertEqual(run["team"], ["Pixel", "Nova", "Sage"])
        self.assertTrue(verify_audit(run))
        self.net.configure("Nova", "revoke", "delegate")
        with self.assertLogs("engine", level="ERROR"):
            run = await self.run_task()
        self.assertEqual(run["status"], "failed")
        self.assertIsNone(run["result"])

    async def test_alt_auditor_without_delegation(self):
        self.net.configure("Atlas", "offline")
        self.net.configure("Nova", "revoke", "review")
        self.net.configure("Sage", "offline")
        run = await self.run_task()
        self.assertEqual(run["team"][1], "Echo")
        self.assertTrue(verify_audit(run))

    async def test_playground(self):
        for count in (5, 10, 20, 50):
            opts = {"size": count, "duplicates": 2, "altered": 1, "seed": 17}
            r = await self.run_task("bad", "custom", **opts)
            self.assertEqual(len(r["result"]["rows"]), count)
            self.assertEqual(len(r["source"]["conflicts"]), 1)
            self.assertEqual(r["result"]["held"], r["comparison"]["difference"])
            self.assertTrue(verify_audit(r))
        with self.assertRaises(ValueError):
            preview("custom", dict(opts, altered=3))
        r = await self.run_task("reviews", accounts=23)
        self.assertEqual(r["comparison"]["baseline"], 23)

    async def test_restrictions_and_recovery(self):
        n = self.net
        n.agents["Atlas"].score = 63
        n.configure("Nova", "offline")
        n.configure("Sage", "offline")
        ident = n.start("audit", "studio", False, {"fault": True})
        request = await self.pending()
        self.assertEqual(request["name"], "Atlas")
        n.control(ident, "approve", request["token"])
        await n.worker
        self.assertEqual(n.agents["Atlas"].tier, "Quarantined")
        n.configure("Atlas", "recover")
        self.assertEqual(n.agents["Atlas"].tier, "Restricted")
        self.assertTrue(verify_audit(n.current))

    async def test_operator_declines_and_approves(self):
        n = self.net
        ident = n.start("audit", "studio", False, {"approval": True})
        for action in ["approve", "reject", "approve", "approve"]:
            request = await self.pending()
            n.control(ident, action, request["token"])
        await n.worker
        self.assertEqual(n.current["team"], ["Scout", "Nova", "Echo"])

    async def test_pause_and_revoke_during_request(self):
        n = self.net
        arrived = asyncio.Event()
        release = asyncio.Event()

        async def generate(role, data, fallback, truth):
            arrived.set()
            await release.wait()
            return truth, "rules"

        with patch.object(n, "generate", generate):
            ident = n.start("audit", "studio", False)
            await arrived.wait()
            n.control(ident, "pause")
            release.set()
            await asyncio.sleep(0)
            self.assertEqual(n.current["team"], [])
            n.configure("Scout", "revoke", "extract")
            n.control(ident, "resume")
            await n.worker
            self.assertEqual(n.current["team"], ["Pixel", "Atlas", "Echo"])
