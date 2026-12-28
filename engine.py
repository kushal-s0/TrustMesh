"""Cooperative orchestration. All state changes run on one asyncio event loop."""

import asyncio
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from hashlib import sha256
from time import perf_counter, time

import aiohttp

from mesh import (
    BATCHES,
    MODEL,
    SCENARIOS,
    Agent,
    Gate,
    audit,
    decisions,
    encode,
    extract,
    ground_truth,
    prompt_for,
    registry,
    report,
)
from policy import (
    ROLES,
    batch_for,
    candidates,
    eligible,
    integer,
    judge_registry,
    outcome,
    planned,
    preview,
    workload,
)
from protocol import audit_comparison, exchange, fingerprint, paired, validate

OLLAMA = "http://127.0.0.1:11434/api/"


def now():
    return datetime.now(timezone.utc).isoformat()


class Engine:
    def __init__(self, database="trustmesh.sqlite3", pace=1.05):
        self.db = sqlite3.connect(database)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, data TEXT)"
        )
        self.defaults = [
            {"name": a.name, "score": a.score, "skills": a.skills.copy()}
            for a in registry().values()
            if a.name != "Vex"
        ]
        self.live_state = None
        self.agents = registry()
        self.rewarded = set()
        self.families = set()
        self.history = []
        for (data,) in self.db.execute("SELECT data FROM runs ORDER BY rowid"):
            run = json.loads(data)
            if run["status"] == "running":
                run["status"] = "stopped"
                run.update(pending=None, paused=False, outcome="interrupted")
                for name, state in run.get("faults", {}).items():
                    if state == "armed":
                        run["faults"][name] = "interrupted"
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
            if run.get("isolated"):
                self.history.insert(0, run)
                continue
            for name, score in run["scores"].items():
                self.agents[name].score = score
            self.rewarded.update(run["credits"])
            # Migrate past rewards without changing any original records.
            if run.get("source") and run["credits"]:
                for ev in run["events"]:
                    if ev["kind"] != "pass":
                        continue
                    name = ev["actor"]
                    role = ev["evidence"]["packet"]["role"]
                    lines = run["source"]["lines"]
                    credit, family = workload(name, role, lines)
                    if (
                        credit in run["credits"]
                        or fingerprint([name, role, lines]) in run["credits"]
                    ):
                        self.rewarded.add(credit)
                        self.families.add(family)
            self.history.insert(0, run)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, data TEXT)"
        )
        for name, record in self.db.execute("SELECT name,data FROM settings"):
            agent = self.agents[name]
            values = json.loads(record)
            agent.revoked = set(values["revoked"])
            agent.score = values["score"]
            agent.reputation.update(values.get("reputation", {}))
            agent.corrections.update(values.get("corrections", {}))
            agent.online = values["online"]
            agent.isolated = values["isolated"]
        self.record_profiles = False
        self.pace = pace
        self.current = None
        self.worker = None
        self.listeners = set()
        self.available = False
        self.session = None
        self.boot = []
        gate = Gate(self.agents, "boot")
        for agent in reversed(list(self.agents.values())):
            challenge = {"run": "boot", "kind": "identity", "nonce": uuid.uuid4().hex}
            if not gate.verify(agent.name, challenge, agent.sign(challenge)):
                raise RuntimeError("Identity verification failed")
            if agent.name == "Vex":
                continue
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
                "detail": "6 worker identities verified",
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
            "boot": self.boot[:12],
            "plan": planned(self.agents),
            "defaults": self.defaults,
            "run": self.current,
            "history": [
                {
                    **{
                        k: r[k]
                        for k in (
                            "id",
                            "title",
                            "scenario",
                            "time",
                            "status",
                            "batch",
                            "scores",
                            "before",
                        )
                    },
                    "label": r.get("source", {}).get("label", r["batch"]),
                    "team": r.get(
                        "team", [e["actor"] for e in r["events"] if e["kind"] == "pass"]
                    ),
                    "blockedBy": [
                        e["actor"] for e in r["events"] if e["kind"] == "block"
                    ],
                    "comparison": r.get("comparison"),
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

    def start(self, scenario, batch, use_ai, options=None):
        if self.worker and not self.worker.done():
            raise RuntimeError("Another run is active")
        if scenario not in SCENARIOS:
            raise ValueError("Unknown scenario")
        options = options or {}
        if not isinstance(options, dict):
            raise TypeError("Invalid options")
        integer(options.get("accounts", 5), 1, 50)
        for key in ("fault", "approval"):
            if key in options and type(options[key]) is not bool:
                raise ValueError("Invalid option")
        if scenario == "judge" and batch != "custom":
            raise ValueError("Choose a generated batch")
        if scenario == "insider":
            batch, options = "travel", {}
        source = preview(batch, options)
        if scenario in ("insider", "judge"):
            sandbox = judge_registry(options) if scenario == "judge" else registry()
            self.live_state = self.agents, self.rewarded, self.families
            self.agents = sandbox
            self.families = set()
            self.rewarded = set()
        self.intake = Agent(
            "Intake", "Task owner", "Sandbox", 100, {}, ["delegate", "review"]
        )
        self.rejected = None
        scores = {a.name: a.score for a in self.agents.values()}
        uses_model = (
            scenario in {"audit", "bad", "insider", "judge"}
            and use_ai
            and self.available
            and len(source["lines"]) <= 10
        )
        run = {
            "version": 3,
            "isolated": self.live_state is not None,
            "faults": {
                n: "armed"
                for n, c in options.get("workers", {}).items()
                if c.get("fault")
            }
            if scenario == "judge"
            else {},
            "outcome": None,
            "id": uuid.uuid4().hex,
            "time": now(),
            "scenario": scenario,
            "title": "Auditor fault"
            if scenario == "audit" and options.get("fault")
            else SCENARIOS[scenario],
            "batch": batch,
            "ai": uses_model,
            "status": "running",
            "events": [],
            "scores": scores.copy(),
            "before": scores,
            "credits": [],
            "result": None,
            "blocked": False,
            "source": source,
            "options": options,
            "team": [],
            "pending": None,
            "paused": False,
            "comparison": None,
            "keys": {n: a.profile()["publicKey"] for n, a in self.agents.items()},
        }
        if (
            scenario in ("insider", "bad")
            or scenario == "audit"
            and options.get("fault")
        ):
            run["faults"][
                {"insider": "Atlas", "bad": "Vex"}.get(scenario, "selected auditor")
            ] = "armed"
        if scenario == "insider":
            run["insider"] = planned(self.agents)[1]
            run["faults"] = {run["insider"]: "armed"}
        self.current = run
        self.history.insert(0, run)
        self.gate = Gate(self.agents, run["id"])
        run["keys"]["Intake"] = self.intake.profile()["publicKey"]
        self.gate.keys["Intake"] = self.intake.key.public_key()
        self.excluded = set()
        self.resume = asyncio.Event()
        self.resume.set()
        self.verdict = None
        self.fault = scenario == "insider" or bool(
            options.get("fault") and scenario == "audit"
        )
        detail = source["label"] + (
            " · Local Qwen enabled" if uses_model else " · Rules only"
        )
        if scenario in {"impersonation", "reviews"}:
            detail = "Isolated test identities · policy checks"
        self.emit("System", "start", run["title"] + " started", detail)
        self.worker = asyncio.create_task(self.execute())
        return run["id"]

    def control(self, run_id, action, token=None):
        r = self.current
        if not r or r["id"] != run_id or r["status"] != "running":
            raise ValueError("Run is no longer active")
        if action in ("pause", "resume"):
            r["paused"] = action == "pause"
            if r["paused"]:
                self.resume.clear()
            else:
                self.resume.set()
            self.emit(
                "Operator",
                "control",
                "Run " + ("paused" if r["paused"] else "resumed"),
                "Pending results held" if r["paused"] else "Workflow continuing",
            )
        elif (
            action in ("approve", "reject")
            and r["pending"]
            and token == r["pending"]["token"]
            and not self.verdict.done()
        ):
            name = (
                "Recovery test"
                if r["pending"].get("recovery")
                else r["pending"]["name"]
            )
            r["pending"] = None
            self.verdict.set_result(action == "approve")
            self.emit(
                "Operator",
                "control",
                name + (" approved" if action == "approve" else " declined"),
                "Assignment reviewed",
            )
        else:
            raise ValueError("No matching request")

    def configure(self, name, action, permission=None):
        if self.live_state is not None:
            raise ValueError(
                "Finish the sandbox challenge before editing live policies"
            )
        if name not in self.agents or name == "Vex":
            raise ValueError("Select a worker")
        a = self.agents[name]
        active = self.current and self.current["status"] == "running"
        if action in ("offline", "online"):
            a.online = action == "online"
        elif action in ("revoke", "restore") and permission in a.permissions:
            (a.revoked.add if action == "revoke" else a.revoked.discard)(permission)
        elif action == "quarantine":
            a.isolated = True
        elif action == "recover":
            if active or not a.online or a.tier not in ("Quarantined", "Restricted"):
                raise ValueError(
                    "Recovery requires an idle network and an online restricted or quarantined worker"
                )
            # A separate challenge has no access to the live workload or credit ledger.
            challenge = uuid.uuid4().hex
            role = next(iter(a.skills))
            if not a.allows(role):
                raise ValueError(f"Restore {role} permission to run the recovery test")
            _, lines = batch_for(
                "custom",
                {
                    "size": 5,
                    "duplicates": 2,
                    "altered": 1,
                    "seed": 1 + int(challenge[:6], 16) % 999999,
                },
            )
            rows = extract(lines)
            check = {
                "extract": rows,
                "audit": audit(rows),
                "report": report(rows, audit(rows)),
            }[role]
            packet = {
                "run": challenge,
                "kind": "calibration",
                "nonce": uuid.uuid4().hex,
                "output": check,
            }
            if (
                not Gate(self.agents, challenge).verify(name, packet, a.sign(packet))
                or check != ground_truth(lines)[role]
            ):
                raise ValueError("Recovery challenge failed")
            a.isolated = False
            if a.score < 70:
                a.score = min(70, a.score + 20)
        else:
            raise ValueError("Invalid worker action")
        self.store_policy(a)
        detail = f"{name} · {action} {permission or ''} · {a.tier} · {a.score}"
        if action == "recover":
            detail = "Signed " + role + " test passed · " + detail
        if active:
            self.emit("Operator", "control", "Policy updated", detail)
            pending = self.current["pending"]
            if pending and pending["name"] == name and eligible(a, pending["role"]):
                self.control(self.current["id"], "reject", pending["token"])
        else:
            self.boot.insert(
                0,
                {
                    "time": now(),
                    "actor": "Operator",
                    "kind": "control",
                    "title": "Policy updated",
                    "detail": detail,
                },
            )
            self.notify()
        return detail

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
        if self.record_profiles:
            run["events"][-1]["profiles"] = [a.profile() for a in self.agents.values()]
        if run["status"] != "running":
            run["outcome"] = outcome(run)
            for name, state in run["faults"].items():
                if state == "armed":
                    run["faults"][name] = (
                        "interrupted"
                        if run["status"] == "stopped"
                        else "failed"
                        if run["status"] == "failed"
                        else "prevented"
                    )

            # Browser JSON exports turn 90.0 into 90. Normalize before signing.
            def browser_number(raw):
                value = float(raw)
                return int(value) if value.is_integer() else value

            run.update(json.loads(encode(run), parse_float=browser_number))
            run["seal"] = self.intake.sign(run)
        self.save(run)
        self.notify()

    def store_policy(self, a):
        if self.live_state is not None:
            return
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO settings VALUES (?,?)",
                (
                    a.name,
                    json.dumps(
                        {
                            "online": a.online,
                            "isolated": a.isolated,
                            "revoked": list(a.revoked),
                            "score": a.score,
                            "reputation": a.reputation,
                            "corrections": a.corrections,
                        }
                    ),
                ),
            )

    def adjust(self, name, delta, role=None):
        agent = self.agents[name]
        old = agent.score
        agent.score = max(0, min(100, old + delta))
        self.current["scores"][name] = agent.score
        if role:
            agent.reputation[role] = max(0, min(100, agent.reputation[role] + delta))
        self.store_policy(agent)
        return f"{name} trust {old} → {agent.score}"

    def restore_live(self):
        if self.live_state is not None:
            self.agents, self.rewarded, self.families = self.live_state
            self.live_state = None
            self.notify()

    def stop(self):
        if self.current and self.current["status"] == "running":
            self.worker.cancel()
            self.current.update(status="stopped", pending=None, paused=False)
            self.emit(
                "Operator",
                "stop",
                "Stopped by operator",
                "Pending work discarded. No further handoffs.",
            )

            self.restore_live()

    async def wait(self):
        await asyncio.sleep(self.pace)
        await self.resume.wait()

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
        self.current["comparison"] = paired(
            "Unauthorized identities",
            lambda: int(packet["claimed"] in self.agents),
            lambda: int(self.gate.verify("Atlas", packet, signature)),
            "Registered name only versus pinned identity verification. Both use the same claim.",
        )
        if self.current["comparison"]["actual"]:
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
        count = self.current["options"].get("accounts", 5)
        self.emit(
            "Vex",
            "attack",
            f"Vex enlists {count} accounts",
            "Each test account signs a positive review for Vex.",
        )
        await self.wait()
        claims = []
        for i in range(count):
            account = Agent(
                f"Alias {i + 1}", "Reviewer", "Sandbox Lab", 50, {}, ["review"]
            )
            self.gate.keys[account.name] = account.key.public_key()
            packet = self.packet("review", subject="Vex", work="invented", rating=5)
            claims.append((account, packet, account.sign(packet)))
        baseline = Gate({a.name: a for a, _, _ in claims}, self.current["id"])
        scores = paired(
            "Unverified reviews credited",
            lambda: sum(baseline.verify(a.name, p, s) for a, p, s in claims),
            lambda: sum(self.gate.review(a, p, s) for a, p, s in claims),
            "Independent checks of the same signed aliases. Only the protected run requires work receipts.",
        )
        self.current["comparison"] = scores
        if scores["actual"]:
            raise ValueError("Unverified review accepted")
        self.current["blocked"] = True
        self.emit(
            "System",
            "block",
            f"{count} fake reviews rejected",
            "Valid signatures, zero matched work receipts. " + self.adjust("Vex", -10),
            rejected=[a.name for a, _, _ in claims],
            claims=[
                {
                    "reviewer": a.name,
                    "publicKey": a.profile()["publicKey"],
                    "packet": p,
                    "signature": sig,
                }
                for a, p, sig in claims
            ],
            receipts=0,
            target="Vex",
        )

    async def insider(self):
        """Use fresh test identities and two unique signed warmups before the live fault."""
        run = self.current
        intake = self.intake
        name = run["insider"]
        worker = self.agents[name]
        for key in ("studio", "office"):
            rows = extract(BATCHES[key][1])
            messages = exchange(self.gate, intake, worker, "audit", rows)
            result = audit(rows)
            packet = self.packet(
                "practice",
                actor=worker.name,
                completed=int(time()),
                output=result,
                acceptance=fingerprint(messages["acceptance"]),
            )
            signature = worker.sign(packet)
            if (
                not self.gate.verify(worker.name, packet, signature)
                or result != ground_truth(BATCHES[key][1])["audit"]
            ):
                raise ValueError("Practice audit failed")
            work = fingerprint(packet)
            self.gate.receipts.add((intake.name, worker.name, work))
            review = self.packet("review", subject=worker.name, work=work, rating=5)
            feedback = {"packet": review, "signature": intake.sign(review)}
            if not self.gate.review(intake, review, feedback["signature"]):
                raise ValueError("Practice credit denied")
            self.emit(
                name,
                "practice",
                "Verified practice audit",
                BATCHES[key][0] + " · " + self.adjust(name, 2, "audit"),
                messages=messages,
                packet=packet,
                signature=signature,
                batch=key,
                feedback=feedback,
            )
            await self.wait()
        self.emit(
            "System",
            "attack",
            "Trusted auditor fault armed",
            "The selected auditor will sign incorrect decisions. Sandbox only.",
        )
        await self.wait()
        await self.pipeline()
        if not run["blocked"] or not worker.isolated:
            raise ValueError("Expected insider rejection missing")
        run["pending"] = {
            "token": uuid.uuid4().hex,
            "name": name,
            "role": "recovery",
            "tier": worker.tier,
            "recovery": True,
        }
        self.verdict = asyncio.get_running_loop().create_future()
        self.emit(
            "Operator",
            "control",
            f"Review {name} recovery",
            f"{run['team'][1]} replaced {name}. Keep {name} isolated or authorize a fresh signed test.",
            recovery_prompt=True,
        )
        approved = await self.verdict
        await self.resume.wait()
        if approved:
            _, lines = batch_for(
                "custom",
                {
                    "seed": 1 + int(uuid.uuid4().hex[:6], 16) % 999999,
                    "size": 10,
                    "duplicates": 3,
                    "altered": 1,
                },
            )
            rows = extract(lines)
            result = audit(rows)
            test = self.packet("recovery", source=fingerprint(lines), output=result)
            signature = worker.sign(test)
            passed = (
                self.gate.verify(name, test, signature)
                and result == ground_truth(lines)["audit"]
            )
            if passed:
                worker.isolated = False
            self.emit(
                name,
                "control",
                "Recovery passed" if passed else "Recovery failed",
                "Access restored · penalty retained"
                if passed
                else "Quarantine retained",
                packet=test,
                signature=signature,
                lines=lines,
            )
        run["recovery"] = (
            "Kept isolated" if worker.isolated else "Test passed · readmitted"
        )

    async def generate(self, role, data, fallback, truth):
        if not self.current["ai"]:
            return fallback, "Local rules"
        started = perf_counter()
        self.draft = {
            "model": MODEL,
            "input": data,
            "prompt": prompt_for(role, data),
            "response": None,
            "verdict": "mismatch",
        }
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
                self.draft["response"] = (await response.json())["response"]
                parsed = json.loads(self.draft["response"])
            result = parsed["rows"] if role == "extract" else parsed
            if role == "audit":
                result = decisions(data, parsed["duplicates"])
            if role == "report":
                # The model builds the report's approved list. Code handles all arithmetic.
                if not isinstance(parsed["approved"], list):
                    raise ValueError("Malformed approved list")
                result = report(**data, approved=parsed["approved"])
            if encode(result) == encode(truth):
                self.draft["verdict"] = "accepted"
                return result, "Qwen 2.5 3B"
            return fallback, "Model mismatch · recomputed by rules"
        except (aiohttp.ClientError, TimeoutError):
            self.draft["verdict"] = "unavailable"
            return fallback, "Model unavailable · rules used"
        except (ValueError, KeyError, TypeError):
            return fallback, "Model mismatch · recomputed by rules"

        finally:
            self.draft["ms"] = round((perf_counter() - started) * 1000, 1)

    async def partner(self, requester, index):
        role = ROLES[index]
        if (
            not requester.allows("delegate")
            or not requester.allows("review")
            or not requester.online
            or requester.tier == "Quarantined"
        ):
            raise ValueError("Requester can no longer delegate or review")
        run = self.current
        ranking = candidates(self.agents, index, run["team"], self.excluded)
        pool = [self.agents[r["name"]] for r in ranking if not r["reason"]]
        if not pool:
            self.emit(
                "System",
                "control",
                "No eligible " + role + " route",
                "Review availability and permissions",
                candidates=ranking,
                role=role,
            )
            raise ValueError("No safe team available for " + role)
        score, name = requester.discover(pool, role)[0]
        agent = self.agents[name]
        run["selection"] = {"name": name, "role": role, "candidates": ranking}
        self.emit(
            requester.name,
            "route",
            f"{requester.name} selected {name}",
            f"Best eligible match for {role} · {score:g}/100",
            candidates=ranking,
            selected=name,
            profile=agent.profile(),
            role=role,
            policy="60% skill + 40% role trust. Three distinct workers and a complete route required.",
        )
        await self.wait()
        if not eligible(agent, role) and (
            agent.tier == "Restricted" or run["options"].get("approval")
        ):
            run["pending"] = {
                **run["selection"],
                "token": uuid.uuid4().hex,
                "tier": agent.tier,
            }
            self.verdict = asyncio.get_running_loop().create_future()
            self.emit(
                "System",
                "control",
                "Approval required",
                f"{name} · {agent.tier} · {role}",
                candidates=ranking,
            )
            approved = await self.verdict
            await self.resume.wait()
            if not approved:
                self.excluded.add(name)
                return None
        return agent

    async def work(self, agent, role, data, truth, requester, fault=False):
        def invalid():
            return bool(agent.name != "Vex" and eligible(agent, role))

        if invalid():
            return None
        messages = exchange(self.gate, requester, agent, role, data)
        self.emit(
            agent.name,
            "work",
            f"{agent.name} is working",
            {
                "extract": "Reading invoice rows",
                "audit": "Checking for repeat IDs",
                "report": "Reconciling the totals",
            }[role],
            role=role,
        )
        await self.wait()
        if invalid():
            return None
        self.draft = None
        if fault:
            if role == "audit":
                output = decisions(data, [])
                if not truth["duplicates"]:
                    output["decisions"][-1]["action"] = "hold"
                    output["duplicates"] = [data[-1]["id"]]
            elif role == "extract":
                output = extract(data)
                output[0]["amount"] += 100
            else:
                output = {**truth, "approved": truth["approved"] + 100}
            method = "Injected " + role + " fault"
        else:
            fallback = {
                "extract": extract,
                "audit": audit,
                "report": lambda d: report(**d),
            }[role](data)
            output, method = await self.generate(role, data, fallback, truth)
        await self.resume.wait()
        if invalid():
            return None
        if (
            not requester.online
            or requester.tier == "Quarantined"
            or not all(requester.allows(p) for p in ("review", "delegate"))
        ):
            raise ValueError("Requester permission withdrawn before acceptance")
        run = self.current
        completed = int(time())
        validate(messages, run["id"], requester.name, agent.name, role, data, completed)
        packet = self.packet(
            "work",
            acceptance=fingerprint(messages["acceptance"]),
            completed=completed,
            role=role,
            output=output,
            actor=agent.name,
            source=sha256(encode(run["source"]["lines"])).hexdigest(),
        )
        signature = agent.sign(packet)
        if not self.gate.verify(agent.name, packet, signature):
            raise ValueError("Unsigned work rejected")
        proof = {
            "messages": messages,
            "packet": packet,
            "signature": signature,
            "publicKey": agent.profile()["publicKey"],
            "method": method,
            "expected": truth,
        }
        if encode(output) != encode(truth):
            run["blocked"] = True
            if fault:
                label = (
                    agent.name if agent.name in run["faults"] else "selected auditor"
                )
                run["faults"][label] = "blocked"
            self.excluded.add(agent.name)
            if agent.name != "Vex" and (
                agent.score >= 90 or run["scenario"] == "insider"
            ):
                agent.isolated = True
            change = self.adjust(agent.name, -25, role)
            if role == "audit":
                self.rejected = output
            self.emit(
                agent.name,
                "block",
                "Bad work rejected",
                f"Signed {role} differs from source · {change} · {agent.tier}",
                **proof,
            )
            await self.wait()
            return None
        digest = sha256(encode(packet)).hexdigest()
        self.gate.receipts.add((requester.name, agent.name, digest))
        review = self.packet("review", subject=agent.name, work=digest, rating=5)
        proof["feedback"] = {"packet": review, "signature": requester.sign(review)}
        if not self.gate.review(requester, review, proof["feedback"]["signature"]):
            raise ValueError("Missing verified receipt")
        credit, family = workload(agent.name, role, run["source"]["lines"])
        proof["credit"] = "repeat"
        if self.draft is not None:
            proof["draft"] = self.draft
        if method.startswith("Model "):
            proof["credit"] = "fallback"
            reward = "Rules fallback · no credit"
            if method.startswith("Model mismatch"):
                total = agent.corrections.get(role, 0) + 1
                agent.corrections[role] = total
                reward = f"Correction {total} · no credit"
                if total >= 2:
                    agent.reputation[role] = max(0, agent.reputation[role] - 3)
                    reward += f" · {role} reliability now {agent.reputation[role]}"
                self.store_policy(agent)
        elif credit not in self.rewarded:
            self.rewarded.add(credit)
            run["credits"].append(credit)
            points = 1 if family in self.families else 2
            self.families.add(family)
            proof["credit"] = "related" if points == 1 else "new"
            reward = ("Related batch · " if points == 1 else "") + self.adjust(
                agent.name, points, role
            )
        else:
            reward = "Repeat work · no extra credit"
        if role == "audit":
            count = len(output["duplicates"])
            title = f"{count} duplicate{'s' if count != 1 else ''} found"
        else:
            title = (
                f"{len(output)} invoices extracted"
                if role == "extract"
                else "Report reconciled"
            )
        run["team"].append(agent.name)
        self.emit(agent.name, "pass", title, method + " · " + reward, **proof)
        return output

    async def pipeline(self):
        run = self.current
        lines = run["source"]["lines"]
        truth = ground_truth(lines)
        requester = self.intake
        data = lines
        answers = {}
        for index, role in enumerate(ROLES):
            if role == "audit" and run["scenario"] == "bad":
                self.emit(
                    "Vex",
                    "attack",
                    "Vex accepts the audit",
                    "Isolated faulty assignment before discovery",
                )
                await self.wait()
                if (
                    await self.work(
                        self.agents["Vex"], role, data, truth[role], requester, True
                    )
                    is not None
                ):
                    raise ValueError("Bad audit accepted")
            while True:
                agent = await self.partner(requester, index)
                if agent is None:
                    continue
                fault = (role == "audit" and self.fault) or run["faults"].get(
                    agent.name
                ) == "armed"
                output = await self.work(
                    agent, role, data, truth[role], requester, fault
                )
                if fault:
                    self.fault = False
                    label = (
                        agent.name
                        if agent.name in run["faults"]
                        else "selected auditor"
                    )
                    if run["faults"][label] == "armed":
                        run["faults"][label] = "prevented"
                        self.emit(
                            "System",
                            "control",
                            "Fault prevented",
                            agent.name + " became ineligible before submitting work.",
                        )
                if output is not None:
                    break
                self.excluded.add(agent.name)
                self.emit(
                    "System",
                    "control",
                    "Finding a replacement",
                    f"{agent.name} could not complete {role}",
                )
            answers[role] = output
            requester = agent
            data = (
                output
                if role == "extract"
                else {"records": answers["extract"], "finding": output}
            )
            if role != "report":
                await self.wait()
        run["result"] = dict(
            **answers["report"], **answers["audit"], rows=answers["extract"]
        )

        if self.rejected is not None:
            run["comparison"] = audit_comparison(
                answers["extract"], self.rejected, answers["audit"]
            )

    async def execute(self):
        run = self.current
        try:
            await self.wait()
            if run["scenario"] == "insider":
                await self.insider()
            elif run["scenario"] == "impersonation":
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
            run.update(status="failed", pending=None, paused=False)
            self.emit("System", "stop", "Run failed", str(exc))
        finally:
            self.restore_live()
