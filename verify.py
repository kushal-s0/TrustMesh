"""Recheck an exported audit's signed work and totals, without running a model."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from mesh import BATCHES, encode, ground_truth, registry
from policy import ROLES, outcome, preview, workload
from protocol import audit_comparison, fingerprint, validate


def verify_audit(run):
    if not run["result"] or run["scenario"] not in {"audit", "bad", "insider", "judge"}:
        raise ValueError("Select a finished invoice audit or recovered bad-work run.")
    source = preview(run["batch"], run.get("options", {}))
    reference = ground_truth(source["lines"])
    modern = run.get("version") in (2, 3)
    if not modern:
        reference["audit"].pop("decisions")
    profiles = registry()
    digest = sha256(encode(source["lines"])).hexdigest()
    if "source" in run and run["source"] != source:
        raise ValueError("Input does not match the synthetic fixture")
    checks = []
    nonces = set()
    previous = "Intake"
    selection = None
    rejected = None
    tasks = set()
    insider = run.get("insider", "Atlas")
    practice = []
    recovered = False

    def check_sig(name, message, signature):
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(run["keys"][name]))
        key.verify(bytes.fromhex(signature), encode(message))
        if message["run"] != run["id"] or message["nonce"] in nonces:
            raise ValueError("Invalid run or repeated message")
        nonces.add(message["nonce"])

    def handoff(proof, sender, worker, role, data):
        messages = proof["messages"]
        for envelope in messages.values():
            message = envelope["message"]
            check_sig(message["sender"], message, envelope["signature"])
        packet = proof["packet"]
        validate(messages, run["id"], sender, worker, role, data, packet["completed"])
        task = messages["assignment"]["message"]["task"]
        if task in tasks or packet["acceptance"] != fingerprint(messages["acceptance"]):
            raise ValueError("Duplicate task or mismatched acceptance")
        tasks.add(task)

    for event in run["events"]:
        if event["kind"] == "route" and run.get("version") == 3:
            evidence = event["evidence"]
            candidate = next(
                (x for x in evidence["candidates"] if not x["reason"]), None
            )
            require(
                candidate is not None
                and candidate["name"] == evidence["selected"]
                and event["actor"] == previous,
                "Invalid partner selection",
            )
            selection = (evidence["selected"], evidence["role"])
            profile = evidence.get("profile") or next(
                (p for p in event.get("profiles", []) if p["name"] == selection[0]),
                None,
            )
            required = {selection[1]}
            if selection[1] != "report":
                required.update(("delegate", "review"))
            require(
                profile
                and profile["name"] == selection[0]
                and profile["publicKey"] == run["keys"][selection[0]]
                and profile["online"]
                and profile["tier"] != "Quarantined"
                and required.issubset(profile["permissions"])
                and selection[1] in profile["skills"],
                "Missing worker permissions",
            )
            continue
        if (
            event["kind"] == "practice"
            or event.get("evidence", {}).get("packet", {}).get("kind") == "recovery"
        ):
            proof = event["evidence"]
            packet = proof["packet"]
            check_sig(insider, packet, proof["signature"])
            if event["kind"] == "practice":
                practice.append(proof["batch"])
                sample = ground_truth(BATCHES[proof["batch"]][1])
                handoff(proof, "Intake", insider, "audit", sample["extract"])
            else:
                sample = ground_truth(proof["lines"])
                if packet["source"] != fingerprint(proof["lines"]):
                    raise ValueError("Recovery input mismatch")
                recovered = True
            if packet["output"] != sample["audit"]:
                raise ValueError("Incorrect challenge response")
            continue
        if event["kind"] not in {"pass", "block"}:
            continue
        proof = event["evidence"]
        packet = proof["packet"]
        public = bytes.fromhex(proof["publicKey"])
        Ed25519PublicKey.from_public_bytes(public).verify(
            bytes.fromhex(proof["signature"]), encode(packet)
        )
        if (
            packet["run"] != run["id"]
            or packet["kind"] != "work"
            or packet["nonce"] in nonces
        ):
            raise ValueError("Wrong run, packet kind or repeated nonce")
        nonces.add(packet["nonce"])
        role = packet["role"]
        actor = event["actor"]
        if run.get("version") == 3 and actor != "Vex":
            require(selection == (actor, role), "Worker differs from selected partner")
            selection = None
        if role not in profiles[actor].skills or packet["kind"] != "work":
            raise ValueError("Wrong assignment")
        if ("source" in run or "source" in packet) and (
            packet["source"] != digest
            or packet["actor"] != actor
            or proof["publicKey"] != run["keys"][actor]
        ):
            raise ValueError("Assignment or input mismatch")
        if modern:
            data = {
                "extract": source["lines"],
                "audit": reference["extract"],
                "report": {
                    "records": reference["extract"],
                    "finding": reference["audit"],
                },
            }[role]
            handoff(proof, previous, actor, role, data)
            if event["kind"] == "pass":
                previous = actor
            else:
                if role == "audit":
                    rejected = packet["output"]
        correct = encode(packet["output"]) == encode(reference[role])
        if correct != (event["kind"] == "pass"):
            raise ValueError("Decision disagrees with the source invoices")
        checks.append((event["actor"], role, event["kind"], sha256(public).hexdigest()))
    workers = [c[0] for c in checks if c[2] == "pass"]
    if (
        tuple(c[1] for c in checks if c[2] == "pass") != ROLES
        or len(set(workers)) != 3
        or "Vex" in workers
        or run.get("team", workers) != workers
    ):
        raise ValueError("Missing or unexpected work in route")
    failures = [c for c in checks if c[2] == "block"]
    if run["scenario"] == "bad" and not any(c[0] == "Vex" for c in failures):
        raise ValueError("Missing rejected adversary assignment")
    if bool(failures) != run["blocked"] or any(c[0] in workers for c in failures):
        raise ValueError("Inconsistent rejection history")
    if run["scenario"] == "insider":
        if (
            practice != ["studio", "office"]
            or [c[0] for c in failures] != [insider]
            or "audit" not in profiles[workers[1]].skills
        ):
            raise ValueError("Incomplete insider challenge")
        if run.get("recovery") != (
            "Test passed · readmitted" if recovered else "Kept isolated"
        ):
            raise ValueError("Incomplete recovery decision")
    if rejected is not None:
        expected = audit_comparison(reference["extract"], rejected, reference["audit"])
        if any(
            run["comparison"][k] != expected[k]
            for k in ("baseline", "actual", "difference", "reports")
        ):
            raise ValueError("Comparison differs from the two reports")
    result = {**reference["report"], **reference["audit"], "rows": reference["extract"]}
    if encode(run["result"]) != encode(result):
        raise ValueError("Report differs from the source")
    return checks


def require(ok, message):
    if not ok:
        raise ValueError(message)


def signature(key, packet, sig):
    Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
        bytes.fromhex(sig), encode(packet)
    )


def verify_identity(run, proof):
    claim = proof["packet"]
    require(
        claim["run"] == run["id"]
        and claim["kind"] == "identity"
        and claim["claimed"] == "Atlas"
        and proof["publicKey"] == run["keys"]["Atlas"],
        "Claim mismatch",
    )
    signature(run["keys"]["Vex"], claim, proof["signature"])
    try:
        signature(proof["publicKey"], claim, proof["signature"])
    except InvalidSignature:
        return "Vex signed the claim · Atlas key rejected it"
    raise ValueError("Impostor accepted")


def verify_reviews(run, proof):
    names = set()
    keys = set()
    nonces = set()
    claims = proof["claims"]
    for c in claims:
        p = c["packet"]
        signature(c["publicKey"], p, c["signature"])
        require(
            p["run"] == run["id"]
            and p["kind"] == "review"
            and p["subject"] == "Vex"
            and p["rating"] == 5
            and p["work"] == "invented",
            "Review mismatch",
        )
        names.add(c["reviewer"])
        keys.add(c["publicKey"])
        nonces.add(p["nonce"])
    require(
        len(names)
        == len(keys)
        == len(nonces)
        == len(claims)
        == run["options"].get("accounts", 5)
        and set(proof["rejected"]) == names
        and proof["receipts"] == 0
        and not run["team"],
        "Review count or receipt mismatch",
    )
    return f"{len(names)} distinct signed reviews · no matching jobs"


def verify_run(run):
    """Check a closed run. Public keys are supplied by the local session."""
    require(
        run["status"] in ("complete", "blocked", "failed", "stopped"),
        "Run still active",
    )
    if run.get("version") != 3:
        verify_audit(run)
        return ["Legacy audit · work signatures and totals only"]
    signature(
        run["keys"]["Intake"],
        {k: v for k, v in run.items() if k != "seal"},
        run["seal"],
    )
    checks = ["Session signature and event history"]
    scores = run["before"].copy()
    credits = []
    receipts = set()
    blocks = 0
    mode = run["scenario"]
    require(run["outcome"] == outcome(run), "Outcome mismatch")
    for event in run["events"]:
        kind = event["kind"]
        actor = event["actor"]
        proof = event["evidence"]
        delta = 0
        if kind == "block":
            blocks += 1
            if mode in ("impersonation", "reviews"):
                actor = "Vex"
                claims = mode == "reviews"
                delta = -10 if claims else -15
                checks.append(
                    verify_reviews(run, proof)
                    if claims
                    else verify_identity(run, proof)
                )
                comp = run["comparison"]
                require(
                    comp["actual"] == 0
                    and comp["baseline"] == (len(proof["claims"]) if claims else 1),
                    "Policy comparison mismatch",
                )
            else:
                delta = -25
                signature(run["keys"][actor], proof["packet"], proof["signature"])
        if kind in ("practice", "pass"):
            worker = proof["packet"]
            signature(run["keys"][actor], worker, proof["signature"])
            sender = proof["messages"]["assignment"]["message"]["sender"]
            feedback = proof["feedback"]
            p = feedback["packet"]
            signature(run["keys"][sender], p, feedback["signature"])
            require(
                p["run"] == run["id"]
                and p["subject"] == actor
                and p["work"] == fingerprint(worker)
                and p["kind"] == "review"
                and p["rating"] == 5
                and p["work"] not in receipts
                and actor != sender,
                "Feedback receipt mismatch",
            )
            receipts.add(p["work"])
            if kind == "practice":
                delta = 2
            else:
                delta = {"new": 2, "related": 1, "repeat": 0, "fallback": 0}[
                    proof["credit"]
                ]
                require(
                    proof["method"].startswith("Model ")
                    == (proof["credit"] == "fallback"),
                    "Fallback credit mismatch",
                )
                if delta:
                    credits.append(
                        workload(actor, worker["role"], run["source"]["lines"])[0]
                    )
        if delta:
            scores[actor] = max(0, min(100, scores[actor] + delta))
        require(event["scores"] == scores, "Event score mismatch")
    require(
        run["scores"] == scores
        and run["credits"] == credits
        and len(set(credits)) == len(credits),
        "Final score or credit mismatch",
    )
    require(bool(blocks) == run["blocked"], "Block count mismatch")
    if run["status"] in ("stopped", "failed"):
        checks.append("Partial run · no completed task certified")
    elif mode in ("impersonation", "reviews"):
        require(blocks == 1 and not receipts, "Missing policy check")
    else:
        verify_audit(run)
        checks.append("Assignments, accepted work and source totals")
    if receipts:
        checks.append(f"{len(receipts)} signed feedback receipts")
    checks.append("Reputation changes and credit arithmetic")
    return checks


def inspect_run(run):
    try:
        return {"ok": True, "checks": verify_run(run)}
    except (
        KeyError,
        TypeError,
        ValueError,
        InvalidSignature,
        AttributeError,
        IndexError,
    ) as e:
        return {
            "ok": False,
            "checks": ["Evidence mismatch · " + (str(e) or type(e).__name__)],
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        run = json.loads(args.path.read_text(encoding="utf8"))
        result = inspect_run(run)
    except (OSError, ValueError) as e:
        parser.exit(1, str(e))
    for line in result["checks"]:
        print(line)
    if not result["ok"]:
        parser.exit(1)
    print(
        "Verified against included session keys. Compare fingerprints with the original profiles."
    )
    for name, key in run.get("keys", {}).items():
        print(name, sha256(bytes.fromhex(key)).hexdigest())
