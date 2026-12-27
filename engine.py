"""Cooperative orchestration. All state changes run on one asyncio event loop."""

import asyncio
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from hashlib import sha256

import aiohttp

from mesh import (
    BATCHES,
    MODEL,
    SCENARIOS,
    Agent,
    Gate,
    audit,
    encode,
    extract,
    ground_truth,
    prompt_for,
    registry,
    report,
)

OLLAMA = "http://127.0.0.1:11434/api/"


def now():
    return datetime.now(timezone.utc).isoformat()


class Engine:
    def __init__(self, database="trustmesh.sqlite3", pace=1.05):
        self.db = sqlite3.connect(database)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, data TEXT)"
        )
        self.agents = registry()
        self.rewarded = set()
        self.history = []
        for (data,) in self.db.execute("SELECT data FROM runs ORDER BY rowid"):
            run = json.loads(data)
            if run["status"] == "running":
                run["status"] = "stopped"
                run["events"].append(
                    {
                        "time": now(),
                        "actor": "System",
                        "kind": "stop",
                        "title": "Server restarted",
                        "detail": "Run interrupted.",
                    }
                )
                self.save(run)
            for name, score in run["scores"].items():
                self.agents[name].score = score
            self.rewarded.update(run["credits"])
            self.history.insert(0, run)
        self.pace = pace
        self.current = None
        self.worker = None
        self.listeners = set()
        self.available = False
        self.session = None
        self.boot = []
        gate = Gate(self.agents, "boot")
        for agent in list(self.agents.values())[:3]:
            challenge = {"run": "boot", "kind": "identity", "nonce": uuid.uuid4().hex}
            if not gate.verify(agent.name, challenge, agent.sign(challenge)):
                raise RuntimeError("Identity verification failed")
            self.boot.insert(
                0,
                {
                    "time": now(),
                    "actor": agent.name,
                    "kind": "identity",
                    "title": agent.name + " verified",
                    "detail": agent.role + " · Ed25519 verified",
                },
            )
        self.boot.insert(
            0,
            {
                "time": now(),
                "actor": "System",
                "kind": "ready",
                "title": "Network ready",
                "detail": "3 agents ready for tasks",
            },
        )

    def save(self, run):
        with self.db:
            self.db.execute(
                "INSERT INTO runs VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                (run["id"], json.dumps(run)),
            )

    def notify(self):
        for listener in self.listeners:
            listener.set()

    def snapshot(self):
        return {
            "agents": [agent.profile() for agent in self.agents.values()],
            "available": self.available,
            "model": MODEL,
            "batches": BATCHES,
            "boot": self.boot,
            "run": self.current,
            "history": [
                {
                    k: r[k]
                    for k in ("id", "title", "scenario", "time", "status", "batch")
                }
                for r in self.history
            ],
        }

    async def probe(self):
        available = False
        try:
            async with self.session.get(
                OLLAMA + "tags", timeout=aiohttp.ClientTimeout(total=2)
            ) as r:
                available = any(m["name"] == MODEL for m in (await r.json())["models"])
        except (aiohttp.ClientError, TimeoutError, ValueError, KeyError):
            pass
        if self.available != available:
            self.available = available
            self.notify()

    def start(self, scenario, batch, use_ai):
        if self.worker and not self.worker.done():
            raise RuntimeError("Another run is active")
        if scenario not in SCENARIOS or batch not in BATCHES:
            raise ValueError("Unknown scenario or batch")
        scores = {a.name: a.score for a in self.agents.values()}
        uses_model = scenario in {"audit", "bad"} and use_ai and self.available
        run = {
            "id": uuid.uuid4().hex,
            "time": now(),
            "scenario": scenario,
            "title": SCENARIOS[scenario],
            "batch": batch,
            "ai": uses_model,
            "status": "running",
            "events": [],
            "scores": scores.copy(),
            "before": scores,
            "credits": [],
            "result": None,
            "blocked": False,
        }
        self.current = run
        self.history.insert(0, run)
        self.gate = Gate(self.agents, run["id"])
        self.excluded = {"Vex"}
        detail = BATCHES[batch][0] + (
            " · Local Qwen enabled" if uses_model else " · Rules only"
        )
        if scenario in {"impersonation", "reviews"}:
            detail = "Isolated test identities · policy checks"
        self.emit("System", "start", run["title"] + " started", detail)
        self.worker = asyncio.create_task(self.execute())
        return run["id"]

    def emit(self, actor, kind, title, detail, **evidence):
        run = self.current
        run["events"].append(
            {
                "time": now(),
                "actor": actor,
                "kind": kind,
                "title": title,
                "detail": detail,
                "evidence": evidence,
                "scores": run["scores"].copy(),
            }
        )
        self.save(run)
        self.notify()

    def adjust(self, name, delta):
        agent = self.agents[name]
        old = agent.score
        agent.score = max(0, min(100, old + delta))
        self.current["scores"][name] = agent.score
        return f"{name} trust {old} → {agent.score}"

    def stop(self):
        if self.current and self.current["status"] == "running":
            self.worker.cancel()
            self.current["status"] = "stopped"
            self.emit(
                "Operator",
                "stop",
                "Stopped by operator",
                "Pending work discarded. No further handoffs.",
            )

    async def wait(self):
        await asyncio.sleep(self.pace)

    def packet(self, kind, **body):
        return dict(kind=kind, run=self.current["id"], nonce=uuid.uuid4().hex, **body)

    async def impersonation(self):
        vex = self.agents["Vex"]
        packet = self.packet("identity", claimed="Atlas")
        signature = vex.sign(packet)
        self.emit(
            "Vex",
            "attack",
            "Vex claims to be Atlas",
            "A signed identity challenge requests Atlas’s permissions.",
        )
        await self.wait()
        if self.gate.verify("Atlas", packet, signature):
            raise ValueError("Impostor accepted")
        self.current["blocked"] = True
        self.emit(
            "System",
            "block",
            "Impersonation blocked",
            "Signature failed against Atlas’s pinned key. " + self.adjust("Vex", -15),
            packet=packet,
            signature=signature,
            publicKey=self.agents["Atlas"].profile()["publicKey"],
        )

    async def reviews(self):
        self.emit(
            "Vex",
            "attack",
            "Vex enlists five accounts",
            "Each test account signs a positive review for Vex.",
        )
        await self.wait()
        denied = []
        for i in range(5):
            account = Agent(
                f"Alias {i + 1}", "Reviewer", "Sandbox Lab", 50, {}, ["review"]
            )
            self.gate.keys[account.name] = account.key.public_key()
            review = self.packet("review", subject="Vex", work="invented", rating=5)
            if self.gate.review(account, review, account.sign(review)):
                raise ValueError("Unverified review accepted")
            denied.append(account.name)
        self.current["blocked"] = True
        self.emit(
            "System",
            "block",
            "5 fake reviews rejected",
            "Valid signatures, zero matched work receipts. " + self.adjust("Vex", -10),
            rejected=denied,
            receipts=0,
            target="Vex",
        )

    async def generate(self, role, data, fallback, truth):
        if not self.current["ai"]:
            return fallback, "Local rules"
        try:
            body = {
                "model": MODEL,
                "prompt": prompt_for(role, data),
                "format": "json",
                "stream": False,
                "options": {"temperature": 0, "num_ctx": 2048, "num_predict": 384},
                "keep_alive": "5m",
            }
            async with self.session.post(
                OLLAMA + "generate", json=body, timeout=aiohttp.ClientTimeout(total=25)
            ) as response:
                response.raise_for_status()
                parsed = json.loads((await response.json())["response"])
            result = parsed["rows"] if role == "extract" else parsed
            if role == "report":
                # The model builds the report's approved list. Code handles all arithmetic.
                if not isinstance(parsed["approved"], list):
                    raise ValueError("Malformed approved list")
                result = report(**data, approved=parsed["approved"])
            if encode(result) == encode(truth):
                return result, "Qwen 2.5 3B"
            return fallback, "Model mismatch · recomputed by rules"
        except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, TypeError):
            return fallback, "Model unavailable or invalid · rules used"

    def partner(self, requester, role):
        if "delegate" not in requester.permissions:
            raise ValueError("Delegation denied")
        pool = [a for a in self.agents.values() if a.name not in self.excluded]
        ranking = requester.discover(pool, role)
        score, name = ranking[0]
        self.emit(
            requester.name,
            "route",
            f"{requester.name} selected {name}",
            f"Best eligible match for {role} · {score:g}/100",
            ranking=ranking,
            policy="60% capability + 40% trust. Minimum trust 40. No self-delegation.",
        )
        return self.agents[name]

    async def work(self, agent, role, data, truth, requester):
        if role not in agent.permissions:
            raise ValueError("Role permission denied")
        self.emit(
            agent.name,
            "work",
            f"{agent.name} is working",
            {
                "extract": "Reading invoice rows",
                "audit": "Checking for repeat IDs",
                "report": "Reconciling the totals",
            }[role],
        )
        await self.wait()
        if agent.name == "Vex":
            output, method = {"duplicates": ["INV-FAKE"]}, "Adversarial fixture"
        else:
            fallback = {
                "extract": extract,
                "audit": audit,
                "report": lambda d: report(**d),
            }[role](data)
            output, method = await self.generate(role, data, fallback, truth)
        packet = self.packet("work", role=role, output=output)
        signature = agent.sign(packet)
        if not self.gate.verify(agent.name, packet, signature):
            raise ValueError("Unsigned work rejected")
        proof = {
            "packet": packet,
            "signature": signature,
            "publicKey": agent.profile()["publicKey"],
            "method": method,
            "expected": truth,
        }
        if encode(output) != encode(truth):
            if agent.name != "Vex":
                raise ValueError("Validation failed")
            self.current["blocked"] = True
            self.emit(
                "Vex",
                "block",
                "Bad work rejected",
                "Signed audit invented an invoice ID. " + self.adjust("Vex", -25),
                **proof,
            )
            return None
        digest = sha256(encode(packet)).hexdigest()
        self.gate.receipts.add((requester.name, agent.name, digest))
        review = self.packet("review", subject=agent.name, work=digest, rating=5)
        if not self.gate.review(requester, review, requester.sign(review)):
            raise ValueError("Missing verified receipt")
        credit = sha256(
            encode([agent.name, role, BATCHES[self.current["batch"]][1]])
        ).hexdigest()
        if credit not in self.rewarded:
            self.rewarded.add(credit)
            self.current["credits"].append(credit)
            reward = self.adjust(agent.name, 2)
        else:
            reward = "Repeat work · no extra credit"
        title = "Report reconciled"
        if role == "extract":
            title = f"{len(output)} invoices extracted"
        elif role == "audit":
            count = len(output["duplicates"])
            title = f"{count} duplicate{'s' if count != 1 else ''} found"
        self.emit(agent.name, "pass", title, method + " · " + reward, **proof)
        return output

    async def pipeline(self):
        run = self.current
        lines = BATCHES[run["batch"]][1]
        truth = ground_truth(lines)
        scout = self.agents["Scout"]
        client = Agent("Intake", "Task owner", "Sandbox", 100, {}, ["review"])
        self.gate.keys[client.name] = client.key.public_key()
        rows = await self.work(scout, "extract", lines, truth["extract"], client)
        await self.wait()
        if run["scenario"] == "bad":
            # Explicit fault injection bypasses ranking, never the result verifier.
            self.emit(
                "Vex",
                "attack",
                "Vex accepts the audit",
                "Test override assigns work to a malicious auditor before discovery.",
            )
            await self.wait()
            await self.work(self.agents["Vex"], "audit", rows, truth["audit"], scout)
            await self.wait()
        auditor = self.partner(scout, "audit")
        await self.wait()
        finding = await self.work(auditor, "audit", rows, truth["audit"], scout)
        await self.wait()
        writer = self.partner(auditor, "report")
        await self.wait()
        totals = await self.work(
            writer,
            "report",
            {"records": rows, "finding": finding},
            truth["report"],
            auditor,
        )
        run["result"] = dict(**totals, **finding, rows=rows)

    async def execute(self):
        run = self.current
        try:
            await self.wait()
            if run["scenario"] == "impersonation":
                await self.impersonation()
            elif run["scenario"] == "reviews":
                await self.reviews()
            else:
                await self.pipeline()
            run["status"] = "blocked" if run["blocked"] else "complete"
            self.emit(
                "System",
                "finish",
                "Audit complete" if run["result"] else "Attack contained",
                "Verified report ready"
                if run["result"]
                else "No unauthorized trust granted",
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logging.getLogger(__name__).exception("Run %s failed", run["id"])
            run["status"] = "failed"
            self.emit("System", "stop", "Run failed", str(exc))
