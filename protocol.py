"""Signed task offers, acceptance receipts and isolated policy measurements."""

from hashlib import sha256
from time import perf_counter_ns, time
from uuid import uuid4

from mesh import encode, report

LIFETIME = 300


def fingerprint(value):
    return sha256(encode(value)).hexdigest()


def signed(sender, body):
    return {"message": body, "signature": sender.sign(body)}


def exchange(gate, requester, worker, role, data):
    issued = int(time())
    offer = {
        "run": gate.run_id,
        "kind": "assignment",
        "nonce": uuid4().hex,
        "sender": requester.name,
        "recipient": worker.name,
        "task": uuid4().hex,
        "role": role,
        "input": fingerprint(data),
        "issued": issued,
        "expires": issued + LIFETIME,
    }
    assignment = signed(requester, offer)
    if not gate.verify(requester.name, offer, assignment["signature"]):
        raise ValueError("Assignment verification failed")
    receipt = {
        "run": gate.run_id,
        "kind": "acceptance",
        "nonce": uuid4().hex,
        "sender": worker.name,
        "recipient": requester.name,
        "task": offer["task"],
        "assignment": fingerprint(assignment),
        "issued": int(time()),
    }
    acceptance = signed(worker, receipt)
    if not gate.verify(worker.name, receipt, acceptance["signature"]):
        raise ValueError("Acceptance rejected")
    messages = {"assignment": assignment, "acceptance": acceptance}
    validate(
        messages, gate.run_id, requester.name, worker.name, role, data, int(time())
    )
    return messages


def validate(messages, run, sender, recipient, role, data, completed):
    offer = messages["assignment"]["message"]
    receipt = messages["acceptance"]["message"]
    if (
        offer["kind"] != "assignment"
        or receipt["kind"] != "acceptance"
        or offer["run"] != run
        or receipt["run"] != run
        or offer["task"] != receipt["task"]
        or (offer["sender"], offer["recipient"]) != (sender, recipient)
        or (receipt["sender"], receipt["recipient"]) != (recipient, sender)
        or receipt["assignment"] != fingerprint(messages["assignment"])
        or offer["role"] != role
        or offer["input"] != fingerprint(data)
        or not offer["issued"] <= receipt["issued"] <= completed < offer["expires"]
        or offer["expires"] - offer["issued"] != LIFETIME
    ):
        raise ValueError("Misaddressed, mismatched or expired assignment")


def timed(fn):
    start = perf_counter_ns()
    result = fn()
    return result, round((perf_counter_ns() - start) / 1_000_000, 4)


def paired(metric, baseline, actual, note):
    before, t0 = timed(baseline)
    after, t1 = timed(actual)
    return {
        "metric": metric,
        "baseline": before,
        "actual": after,
        "baselineMs": t0,
        "actualMs": t1,
        "note": note,
    }


def audit_comparison(records, submitted, verified):
    """Both reports consume the same rows. Only the auditor decision stream differs."""
    baseline, ms = timed(lambda: report(records, submitted))
    protected, verified_ms = timed(lambda: report(records, verified))
    return {
        "metric": "Approved amount",
        "currency": True,
        "baseline": baseline["approved"],
        "actual": protected["approved"],
        "baselineMs": ms,
        "actualMs": verified_ms,
        "reports": [baseline, protected],
        "difference": baseline["approved"] - protected["approved"],
        "note": "Both totals use the same rows. The baseline trusts the signed draft. The protected report uses the verified replacement. Times cover report computation only.",
    }
