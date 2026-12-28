"""Regressions for the judge's live code change, combined faults and evidence."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import Engine
from mesh import BATCHES, registry
from policy import workload
from verify import inspect_run, verify_run


def batch(workers):
    return {
        "size": 10,
        "seed": 401,
        "duplicates": 3,
        "altered": 1,
        "workers": workers,
        "prediction": "recovered",
    }


class JudgeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.n = Engine(":memory:", 0)
        self.addCleanup(self.n.db.close)

    async def run_case(self, scenario="judge", options=None):
        self.n.start(
            scenario,
            "custom" if scenario == "judge" else "travel",
            False,
            options or batch({}),
        )
        await asyncio.wait_for(self.n.worker, 2)
        r = self.n.current
        self.assertTrue(verify_run(r))
        return r

    async def test_replacement_is_dynamic(self):
        def changed():
            agents = registry()
            agents["Nova"].skills["audit"] = 70
            return agents

        with patch("engine.registry", changed):
            n = self.n
            ident = n.start("insider", "studio", False)
            for _ in range(100):
                if n.current["pending"]:
                    break
                await asyncio.sleep(0)
            self.assertIn("Sage replaced", n.current["events"][-1]["detail"])
            n.control(ident, "approve", n.current["pending"]["token"])
            await n.worker
            self.assertEqual(n.current["team"][1], "Sage")
            self.assertTrue(verify_run(n.current))

    async def test_equivalent_credit_after_restart(self):
        with tempfile.TemporaryDirectory() as home:
            db = Path(home) / "judge.db"
            label, rows = BATCHES["studio"]
            ordered = [rows[2], *rows[:2], *rows[3:]]
            related = [*ordered[:-1], ordered[-1].replace("2100", "2150")]
            for lines, credits, score in [
                (rows, 3, 96),
                (ordered, 0, 96),
                (related, 3, 97),
            ]:
                with patch.dict(BATCHES, {"equivalent": (label, lines)}):
                    n = Engine(db, 0)
                    try:
                        n.start("audit", "equivalent", False)
                        await n.worker
                        self.assertEqual(len(n.current["credits"]), credits)
                        self.assertEqual(n.current["scores"]["Scout"], score)
                        self.assertTrue(verify_run(n.current))
                    finally:
                        n.db.close()

    def test_order_and_multiplicity(self):
        first = "AA-1 | Arc | 90"
        second = "AA-1 | Arc | 110"

        def key(*rows):
            return workload("Atlas", "audit", rows)[0]

        self.assertNotEqual(key(first, second), key(second, first))
        self.assertNotEqual(key(first, second), key(first, second, second))
        self.assertEqual(key(first, second, first), key(first, first, second))

    async def test_armed_worker_goes_offline(self):
        n = self.n
        n.start("audit", "travel", False, {"fault": True})
        for _ in range(100):
            e = n.current["events"][-1]
            if e["kind"] == "work" and e["actor"] == "Atlas":
                n.configure("Atlas", "offline")
                break
            await asyncio.sleep(0)
        await n.worker
        self.assertEqual(n.current["outcome"], "prevented")
        self.assertEqual(n.current["team"][1], "Nova")
        self.assertTrue(verify_run(n.current))

    async def test_combined_failures(self):
        live = self.n.snapshot()["agents"]
        r = await self.run_case(
            options=batch(
                {name: {"fault": True} for name in ["Scout", "Atlas", "Echo"]}
            )
        )
        self.assertEqual(r["team"], ["Pixel", "Nova", "Sage"])
        self.assertEqual(r["outcome"], "recovered")
        self.assertEqual(set(r["faults"].values()), {"blocked"})
        self.assertEqual(self.n.snapshot()["agents"], live)
        self.assertFalse(self.n.rewarded)

    async def test_unused_fault_and_skill_override(self):
        r = await self.run_case(
            options=batch(
                {
                    "Nova": {"score": 99, "skills": {"audit": 100}},
                    "Atlas": {"fault": True},
                }
            )
        )
        self.assertEqual(r["team"][1], "Nova")
        self.assertEqual(r["faults"]["Atlas"], "prevented")
        self.assertEqual(r["outcome"], "prevented")

    async def test_failed_and_cancelled_preserve_state(self):
        live = self.n.agents
        with self.assertLogs("engine", level="ERROR"):
            r = await self.run_case(
                options=batch(
                    {name: {"online": False} for name in live if name != "Vex"}
                )
            )
        self.assertEqual(r["outcome"], "failed")
        self.assertIs(self.n.agents, live)
        self.n.start("judge", "custom", False, batch({"Atlas": {"fault": True}}))
        self.n.stop()
        await asyncio.gather(self.n.worker, return_exceptions=True)
        self.assertEqual(self.n.current["outcome"], "interrupted")
        self.assertTrue(verify_run(self.n.current))
        self.assertIs(self.n.agents, live)

    async def test_claims_and_timeline(self):
        for scenario in ["reviews", "impersonation", "bad", "audit"]:
            r = await self.run_case(scenario)
            self.assertTrue(verify_run(json.loads(json.dumps(r))))
            r["scores"]["Scout"] -= 1
            self.assertFalse(inspect_run(r)["ok"])

    async def test_underlying_claim_checks(self):
        r = await self.run_case("reviews", {"accounts": 50})
        proof = next(e["evidence"] for e in r["events"] if e["kind"] == "block")
        self.assertEqual(len(proof["claims"]), 50)
        proof["claims"][0]["packet"]["rating"] = 3
        del r["seal"]
        r["seal"] = self.n.intake.sign(r)
        self.assertFalse(inspect_run(r)["ok"])

    async def test_model_inspection(self):
        class Fake:
            def post(self, *a, **kw):
                return self

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            def raise_for_status(self):
                pass

            async def json(self):
                return {"response": "{}"}

        n = self.n
        n.available = True
        n.session = Fake()
        n.start("audit", "studio", True)
        await n.worker
        self.assertTrue(verify_run(n.current))
        for e in n.current["events"]:
            if e["kind"] == "pass":
                d = e["evidence"]["draft"]
                self.assertEqual(d["response"], "{}")
                self.assertEqual(d["verdict"], "mismatch")
                self.assertIn("prompt", d)
                self.assertGreaterEqual(d["ms"], 0)
        self.assertFalse(n.current["credits"])

    async def test_invalid_setting_never_swaps_live_agents(self):
        agents = self.n.agents
        with self.assertRaises(ValueError):
            self.n.start("judge", "custom", False, batch({"Atlas": {"score": 101}}))
        self.assertIs(agents, self.n.agents)
