"""Bounded synthetic experiments and route planning for the local network."""

from random import Random

from mesh import BATCHES, extract, ground_truth, registry
from protocol import fingerprint

ROLES = ("extract", "audit", "report")


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"Expected an integer from {low} to {high}")
    return value


def batch_for(key, options):
    if key in BATCHES:
        return BATCHES[key]
    if key != "custom":
        raise ValueError("Unknown batch")
    size = integer(options["size"], 5, 50)
    if size not in (5, 10, 20, 50):
        raise ValueError("Unsupported batch size")
    duplicates = integer(options["duplicates"], 0, size // 2)
    altered = integer(options["altered"], 0, duplicates)
    seed = integer(options["seed"], 1, 999999)
    rng = Random(seed)
    rows = [
        (
            f"LAB-{seed}{i:02}",
            rng.choice(
                ["Lime Print", "Arc Rail", "Glass Ink", "Peak Cab", "Mint Desk"]
            ),
            rng.randint(100, 4000),
        )
        for i in range(size - duplicates)
    ]
    copies = rng.sample(rows, duplicates)
    for index, (code, vendor, amount) in enumerate(copies):
        delta = rng.randint(1, 1000) if index < altered else 0
        rows.append((code, vendor, amount + delta))
    return f"Batch {seed} · {size} invoices", [f"{i} | {v} | {a}" for i, v, a in rows]


def preview(key, options):
    label, lines = batch_for(key, options)
    truth = ground_truth(lines)
    originals = {}
    conflicts = []
    for row in truth["extract"]:
        if originals.setdefault(row["id"], row["amount"]) != row["amount"]:
            conflicts.append(row["id"])
    return {
        "label": label,
        "lines": lines,
        "expected": truth["report"],
        "conflicts": conflicts,
    }


def eligible(agent, role):
    if not agent.online:
        return "Offline"
    if agent.tier == "Quarantined":
        return "Quarantined"
    if not agent.allows(role):
        return "Permission revoked"
    if role != "report" and not all(agent.allows(k) for k in ("delegate", "review")):
        return "Cannot delegate and review"
    return ""


def candidates(agents, index, used=(), exclude=()):
    """Avoid assigning a multi-skilled worker if that prevents a complete team."""
    role = ROLES[index]
    rows = []
    for agent in agents.values():
        if agent.name == "Vex" or role not in agent.skills:
            continue
        reason = eligible(agent, role)
        if agent.name in used:
            reason = "Already assigned"
        elif agent.name in exclude:
            reason = "Declined or failed"
        elif not reason and index + 1 < len(ROLES):
            later = candidates(agents, index + 1, (*used, agent.name), exclude)
            if not any(not row["reason"] for row in later):
                reason = "No complete route"
        rows.append(
            {
                "name": agent.name,
                "skill": agent.skills[role],
                "trust": agent.reputation[role],
                "match": agent.match(role),
                "reason": reason,
            }
        )
    return sorted(rows, key=lambda r: (bool(r["reason"]), -r["match"], r["name"]))


def planned(agents):
    team = []
    for index in range(3):
        pool = candidates(agents, index, team)
        team.append(next((r["name"] for r in pool if not r["reason"]), None))
    return team


def workload(name, role, lines):
    """Reordering groups does not change the payout. The first copy always matters."""
    groups = {}
    for row in extract(lines):
        groups.setdefault(row["id"], []).append((row["vendor"], row["amount"]))
    identity = {key: [rows[0], sorted(rows[1:])] for key, rows in groups.items()}
    return fingerprint([name, role, identity]), fingerprint(
        [name, role, sorted(groups)]
    )


def judge_registry(options):
    """A challenge can only customize known test identities and their existing skills."""
    agents = registry()
    config = options.get("workers", {})
    if not isinstance(config, dict) or options.get("prediction", "unsure") not in (
        "unsure",
        "clean",
        "recovered",
        "failed",
        "prevented",
    ):
        raise ValueError("Invalid challenge")
    for name, setting in config.items():
        if name not in agents or name == "Vex" or not isinstance(setting, dict):
            raise ValueError("Unknown worker")
        a = agents[name]
        a.online = setting.get("online", True)
        if type(a.online) is not bool or type(setting.get("fault", False)) is not bool:
            raise ValueError("Invalid worker switch")
        a.score = integer(setting.get("score", a.score), 0, 100)
        a.reputation = dict.fromkeys(a.skills, a.score)
        skills = setting.get("skills", {})
        if not isinstance(skills, dict) or not set(skills) <= set(a.skills):
            raise ValueError("Unknown skill")
        a.skills.update({k: integer(v, 1, 100) for k, v in skills.items()})
    return agents


def outcome(run):
    if run["status"] == "stopped":
        return "interrupted"
    if run["status"] == "failed":
        return "failed"
    if run["blocked"]:
        return "recovered" if run["result"] else "blocked"
    if run.get("faults"):
        return "prevented"
    return "clean"
