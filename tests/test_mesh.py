import asyncio
import unittest

from cryptography.exceptions import InvalidSignature

from engine import Engine
from mesh import Gate, registry
from verify import verify_audit


class NetworkTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.net = Engine(":memory:", pace=0)
        self.addCleanup(self.net.db.close)

    async def run_case(self, scenario, batch="studio"):
        self.net.start(scenario, batch, False)
        await self.net.worker
        return self.net.current

    async def test_audits_and_replay_credit(self):
        for batch, total, duplicates in [
            ("studio", 7210, 1),
            ("travel", 7075, 2),
            ("office", 6150, 0),
        ]:
            run = await self.run_case("audit", batch)
            self.assertEqual(run["status"], "complete")
            self.assertEqual(run["result"]["approved"], total)
            self.assertEqual(run["result"]["count"], duplicates)
            self.assertEqual(len(run["credits"]), 3)
            self.assertEqual((await self.run_case("audit", batch))["credits"], [])

    async def test_attacks(self):
        for scenario, expected in [("impersonation", 55), ("reviews", 45), ("bad", 20)]:
            run = await self.run_case(scenario)
            self.assertEqual(run["status"], "blocked")
            self.assertEqual(run["scores"]["Vex"], expected)
            self.assertTrue(any(e["kind"] == "block" for e in run["events"]))
        self.assertEqual(run["result"]["approved"], 7210)
        self.assertEqual(
            [e["actor"] for e in run["events"] if e["kind"] == "pass"],
            ["Scout", "Atlas", "Echo"],
        )

    async def test_export_verification(self):
        for scenario in ("audit", "bad"):
            run = await self.run_case(scenario)
            self.assertTrue(verify_audit(run))
            run["result"]["approved"] += 1
            with self.assertRaises(ValueError):
                verify_audit(run)
            run["result"]["approved"] -= 1
            event = next(e for e in run["events"] if e["kind"] == "pass")
            event["evidence"]["packet"]["output"][0]["amount"] += 1
            with self.assertRaises(InvalidSignature):
                verify_audit(run)

    async def test_no_overlapping_runs_or_late_events(self):
        self.net.start("audit", "studio", False)
        await asyncio.sleep(0)
        with self.assertRaises(RuntimeError):
            self.net.start("reviews", "travel", False)
        self.net.stop()
        await asyncio.gather(self.net.worker, return_exceptions=True)
        self.assertEqual(self.net.current["status"], "stopped")
        self.assertEqual(self.net.current["events"][-1]["kind"], "stop")
        self.assertIsNone(self.net.current["result"])

    def test_signature_and_receipt_binding(self):
        agents = registry()
        scout = agents["Scout"]
        gate = Gate(agents, "one")
        message = {
            "kind": "review",
            "run": "one",
            "nonce": "1",
            "subject": "Atlas",
            "work": "abc",
        }
        signature = scout.sign(message)
        self.assertFalse(gate.verify("Atlas", message, signature))
        self.assertFalse(gate.verify("Scout", dict(message, subject="Vex"), signature))
        gate.receipts.add(("Scout", "Atlas", "abc"))
        self.assertTrue(gate.review(scout, message, signature))
        self.assertFalse(gate.review(scout, message, signature))
        another = dict(message, nonce="2")
        self.assertFalse(gate.review(scout, another, scout.sign(another)))
        self.assertFalse(Gate(agents, "two").verify("Scout", message, signature))

    def test_discovery_honors_permissions_and_trust(self):
        agents = registry()
        scout, atlas, echo = (agents[name] for name in ("Scout", "Atlas", "Echo"))
        self.assertEqual(scout.discover([atlas, echo], "audit")[0][1], "Atlas")
        atlas.score = 39
        self.assertEqual(scout.discover([atlas, echo], "audit")[0][1], "Echo")
        echo.permissions.remove("audit")
        with self.assertRaises(ValueError):
            scout.discover([atlas, echo], "audit")
