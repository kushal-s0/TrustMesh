"""Recheck an exported audit's signed work and totals, without running a model."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from mesh import BATCHES, encode, ground_truth, registry
from policy import ROLES, preview
from protocol import audit_comparison, fingerprint, validate


def verify_audit(run):
    if not run["result"] or run["scenario"] not in {"audit", "bad", "insider"}:
        raise ValueError("Select a finished invoice audit or recovered bad-work run.")
    source = preview(run["batch"], run.get("options", {}))
    reference = ground_truth(source["lines"])
    modern = run.get("version") == 2
    if not modern:
        reference["audit"].pop("decisions")
    profiles = registry()
    digest = sha256(encode(source["lines"])).hexdigest()
    if "source" in run and run["source"] != source:
        raise ValueError("Input does not match the synthetic fixture")
    checks = []
    nonces = set()
    previous = "Intake"
    rejected = None
    tasks = set()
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
        if (
            event["kind"] == "practice"
            or event.get("evidence", {}).get("packet", {}).get("kind") == "recovery"
        ):
            proof = event["evidence"]
            packet = proof["packet"]
            check_sig("Atlas", packet, proof["signature"])
            if event["kind"] == "practice":
                practice.append(proof["batch"])
                sample = ground_truth(BATCHES[proof["batch"]][1])
                handoff(proof, "Intake", "Atlas", "audit", sample["extract"])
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
            or [c[0] for c in failures] != ["Atlas"]
            or workers[1] != "Nova"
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        checks = verify_audit(json.loads(args.path.read_text(encoding="utf8")))
    except (OSError, KeyError, TypeError, ValueError, InvalidSignature) as error:
        parser.exit(1, f"Verification failed: {error or type(error).__name__}\n")
    for name, role, decision, key_hash in checks:
        print(f"{name} / {role} / signature OK / {decision} / {key_hash}")
    print(
        "Report matches source. Compare fingerprints to the original session profiles."
    )
