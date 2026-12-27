"""Recheck an exported audit's signed work and totals, without running a model."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from mesh import BATCHES, encode, ground_truth


def verify_audit(run):
    if not run["result"] or run["scenario"] not in {"audit", "bad"}:
        raise ValueError("Select a finished invoice audit or recovered bad-work run.")
    reference = ground_truth(BATCHES[run["batch"]][1])
    expected = [
        ("Scout", "extract", "pass"),
        ("Atlas", "audit", "pass"),
        ("Echo", "report", "pass"),
    ]
    if run["scenario"] == "bad":
        expected.insert(1, ("Vex", "audit", "block"))
    checks = []
    nonces = set()
    for event in run["events"]:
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
        correct = encode(packet["output"]) == encode(reference[role])
        if correct != (event["kind"] == "pass"):
            raise ValueError("Decision disagrees with the source invoices")
        checks.append((event["actor"], role, event["kind"], sha256(public).hexdigest()))
    if [check[:3] for check in checks] != expected:
        raise ValueError("Missing or unexpected work in the demo route")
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
    for name, role, decision, fingerprint in checks:
        print(f"{name} / {role} / signature OK / {decision} / {fingerprint}")
    print(
        "Report matches source. Compare fingerprints to the original session profiles."
    )
