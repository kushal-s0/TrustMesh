"""End-to-end invariants for signed workflows and operator intervention."""

import asyncio
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature

from engine import Engine
from mesh import BATCHES, Gate, audit, decisions, extract, registry, report
from protocol import audit_comparison, exchange, validate
from verify import verify_audit


class Handoffs(unittest.TestCase):
    def test_decisions_drive_money(self):
        rows = extract(BATCHES["travel"][1])
        signed = decisions(rows, [])
        verified = audit(rows)
        self.assertEqual(report(rows, signed)["approved"], 10175)
        self.assertEqual(report(rows, verified)["approved"], 7075)
        self.assertEqual(audit_comparison(rows, verified, verified)["difference"], 0)
        signed["decisions"].pop()
        with self.assertRaises(ValueError):
            report(rows, signed)

    def test_wrong_recipient_source_and_expiry(self):
        agents = registry()
        messages = exchange(
            Gate(agents, "id"), agents["Scout"], agents["Atlas"], "audit", ["example"]
        )
        expires = messages["assignment"]["message"]["expires"]
        for name, data, when in [
            ("Atlas", ["example"], expires),
            ("Nova", ["example"], expires - 1),
            ("Atlas", [], expires - 1),
        ]:
            with self.assertRaises(ValueError):
                validate(messages, "id", "Scout", name, "audit", data, when)


class Challenge(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "state.sqlite3"
        self.net = Engine(self.db, 0)
        self.addCleanup(self.net.db.close)

    async def decision(self, action):
        n = self.net
        ident = n.start("insider", "studio", False)
        for _ in range(100):
            if n.current["pending"]:
                break
            await asyncio.sleep(0)
        self.assertTrue(n.current["pending"]["recovery"])
        self.assertTrue(n.agents["Atlas"].isolated)
        with self.assertRaises(ValueError):
            n.configure("Scout", "offline")
        n.control(ident, action, n.current["pending"]["token"])
        await n.worker
        self.assertEqual(n.current["scores"]["Atlas"], 75)
        self.assertEqual(n.current["comparison"]["difference"], 3100)
        self.assertTrue(verify_audit(n.current))
        return n.current

    async def test_recovery_and_live_isolation(self):
        n = self.net
        n.configure("Atlas", "offline")
        r = await self.decision("approve")
        self.assertIn("readmitted", r["recovery"])
        self.assertFalse(n.agents["Atlas"].online)
        reopened = Engine(self.db, 0)
        self.addCleanup(reopened.db.close)
        self.assertEqual(reopened.agents["Scout"].score, 94)
        self.assertFalse(reopened.agents["Atlas"].online)
        self.assertFalse(reopened.rewarded)

    async def test_keep_isolated(self):
        r = await self.decision("reject")
        self.assertEqual(r["recovery"], "Kept isolated")
        self.assertEqual(r["team"], ["Scout", "Nova", "Echo"])

    async def test_stop_before_replacement(self):
        n = self.net
        before = n.agents
        n.start("insider", "studio", False)
        for _ in range(100):
            if n.current["blocked"]:
                break
            await asyncio.sleep(0)
        self.assertTrue(n.current["blocked"])
        n.stop()
        await asyncio.gather(n.worker, return_exceptions=True)
        self.assertIsNone(n.current["comparison"])
        self.assertIs(n.agents, before)

    async def test_zero_duplicates_and_false_positive(self):
        n = self.net
        n.start("bad", "office", False)
        await n.worker
        self.assertTrue(verify_audit(n.current))
        self.assertEqual(n.current["comparison"]["difference"], -3500)
        self.assertEqual(n.current["result"]["held"], 0)

    async def test_role_reputation_and_corrected_drafts(self):
        n = self.net

        async def mismatch(role, data, fallback, truth):
            return (
                fallback,
                "Model mismatch" if role == "extract" else "Model unavailable",
            )

        with patch.object(n, "generate", mismatch):
            for _ in range(2):
                n.start("audit", "studio", False)
                await n.worker
                self.assertTrue(verify_audit(n.current))
                self.assertFalse(n.current["credits"])
        reopened = Engine(self.db, 0)
        self.addCleanup(reopened.db.close)
        scout = reopened.agents["Scout"]
        self.assertEqual(scout.score, 94)
        self.assertEqual(scout.corrections, {"extract": 2})
        self.assertEqual(scout.reputation, {"extract": 91, "report": 94})
        self.assertFalse(reopened.agents["Atlas"].corrections)

    async def test_export_checks_messages_and_comparison(self):
        r = await self.decision("approve")
        for key in ("assignment", "acceptance"):
            altered = deepcopy(r)
            proof = next(
                e["evidence"] for e in altered["events"] if e["kind"] == "pass"
            )
            proof["messages"][key]["message"]["recipient"] = "Pixel"
            with self.assertRaises(InvalidSignature):
                verify_audit(altered)
        r["comparison"]["actual"] += 1
        with self.assertRaises(ValueError):
            verify_audit(r)
