"""Real, isolated checks for the dashboard. No model, network, or persistent writes."""

import asyncio
from time import perf_counter

from engine import Engine
from mesh import Gate
from verify import verify_audit


async def audit(net, scenario="audit"):
    net.start(scenario, "studio", False)
    await net.worker
    return net.current


async def check(net, case):
    if case in ("impersonation", "reviews", "bad"):
        run = await audit(net, case)
        event = next(e for e in run["events"] if e["kind"] == "block")
        expected = {"impersonation": 55, "reviews": 60, "bad": 45}
        ok = run["status"] == "blocked" and run["scores"]["Vex"] == expected[case]
        if case == "bad":
            ok = ok and bool(verify_audit(run))
        return ok, event["detail"]
    if case == "credit":
        first = await audit(net)
        again = await audit(net)
        return (
            len(first["credits"]) == 3
            and again["status"] == "complete"
            and first["scores"] == again["scores"],
            f"Second pass issued {len(again['credits'])} new credits",
        )
    if case == "receipt":
        scout = net.agents["Scout"]
        gate = Gate(net.agents, "test")
        gate.receipts.add(("Scout", "Atlas", "audit1"))
        accepted = []
        for nonce in ("1", "2"):
            message = {
                "run": "test",
                "nonce": nonce,
                "kind": "review",
                "subject": "Atlas",
                "work": "audit1",
            }
            accepted.append(gate.review(scout, message, scout.sign(message)))
        return accepted == [
            True,
            False,
        ], f"Accepted {sum(accepted)} of 2 requests for one receipt"
    if case in ("revoked", "low", "offline"):
        if case == "low":
            net.agents["Atlas"].score = 39
        else:
            net.configure(
                "Atlas", "revoke" if case == "revoked" else "offline", "audit"
            )
        run = await audit(net)
        return (
            run["team"] == ["Scout", "Nova", "Echo"] and bool(verify_audit(run)),
            " → ".join(run["team"]),
        )
    if case == "stop":
        net.start("audit", "studio", False)
        await asyncio.sleep(0)
        net.stop()
        await asyncio.gather(net.worker, return_exceptions=True)
        return net.current["status"] == "stopped" and not net.current[
            "result"
        ], net.current["events"][-1]["detail"]
    raise ValueError("Unknown check")


CASES = {
    "impersonation": "Impersonation",
    "reviews": "Fake reviews",
    "bad": "Bad work and recovery",
    "credit": "Duplicate credit",
    "receipt": "Reused receipt",
    "revoked": "Revoked permission",
    "low": "Trust below 40",
    "offline": "Auditor offline",
    "stop": "Emergency stop",
}


async def suite():
    results = []
    for case, title in CASES.items():
        start = perf_counter()
        net = Engine(":memory:", pace=0)
        try:
            passed, detail = await asyncio.wait_for(check(net, case), 3)
        except Exception as error:  # noqa: BLE001
            passed, detail = False, str(error) or type(error).__name__
        finally:
            net.stop()
            net.db.close()
        results.append(
            {
                "title": title,
                "passed": passed,
                "detail": detail,
                "ms": round((perf_counter() - start) * 1000, 2),
            }
        )
    return results
