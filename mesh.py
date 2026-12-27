"""Local test identities, discovery policy and independently checkable invoice work."""

import json
import re
from dataclasses import dataclass, field
from hashlib import sha256

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

BATCHES = {
    "studio": (
        "Studio expenses",
        [
            "INV-401 | Pixel Supply | 2800",
            "INV-402 | Wave Audio | 1350",
            "INV-403 | Finch Paper | 960",
            "INV-402 | Wave Audio | 1350",
            "INV-404 | Metro Print | 2100",
        ],
    ),
    "travel": (
        "Team travel",
        [
            "TR-108 | West Cab | 840",
            "TR-112 | Dawn Rail | 2260",
            "TR-108 | West Cab | 840",
            "TR-115 | Hill Stay | 3500",
            "TR-112 | Dawn Rail | 2260",
            "TR-117 | Sun Cafe | 475",
        ],
    ),
    "office": (
        "Office supplies",
        [
            "OF-021 | Finch Paper | 650",
            "OF-023 | Mono Ink | 1000",
            "OF-024 | Mono Ink | 1000",
            "OF-025 | North Desk | 3500",
        ],
    ),
}
SCENARIOS = {
    "audit": "Invoice audit",
    "impersonation": "Impersonation",
    "reviews": "Fake reviews",
    "bad": "Bad work",
}
MODEL = "qwen2.5:3b"


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


@dataclass
class Agent:
    name: str
    role: str
    owner: str
    score: int
    skills: dict
    permissions: list
    key: Ed25519PrivateKey = field(
        default_factory=Ed25519PrivateKey.generate, repr=False
    )

    online: bool = True
    isolated: bool = False
    revoked: set = field(default_factory=set)

    @property
    def tier(self):
        if self.isolated or self.score < 40:
            return "Quarantined"
        if self.score < 70:
            return "Restricted"
        return "Trusted" if self.score < 90 else "Highly trusted"

    def allows(self, action):
        return action in self.permissions and action not in self.revoked

    def profile(self):
        public = self.key.public_key().public_bytes_raw()
        return {
            "name": self.name,
            "role": self.role,
            "owner": self.owner,
            "score": self.score,
            "skills": list(self.skills),
            "permissions": [p for p in self.permissions if self.allows(p)],
            "grants": self.permissions,
            "online": self.online,
            "tier": self.tier,
            "ratings": self.skills,
            "fingerprint": sha256(public).hexdigest(),
            "publicKey": public.hex(),
        }

    def sign(self, payload):
        return self.key.sign(encode(payload)).hex()

    def discover(self, pool, capability):
        # A specialist wins by default. No self-selection or unchecked delegation.
        ranked = []
        for candidate in pool:
            skill = candidate.skills.get(capability)
            if (
                candidate is self
                or not skill
                or candidate.score < 40
                or not candidate.online
                or candidate.tier == "Quarantined"
                or not candidate.allows(capability)
            ):
                continue
            ranked.append(
                (round(0.6 * skill + 0.4 * candidate.score, 1), candidate.name)
            )
        if not ranked:
            raise ValueError("No qualified partner")
        return sorted(ranked, key=lambda item: (-item[0], item[1]))


def registry():
    return {
        agent.name: agent
        for agent in [
            Agent(
                "Scout",
                "Extractor",
                "Orbit Ops",
                94,
                {"extract": 100, "report": 60},
                ["extract", "report", "delegate", "review"],
            ),
            Agent(
                "Atlas",
                "Auditor",
                "Northstar Labs",
                97,
                {"audit": 100, "extract": 60},
                ["audit", "extract", "delegate", "review"],
            ),
            Agent(
                "Echo",
                "Reporter",
                "Signal Studio",
                92,
                {"report": 100, "audit": 65},
                ["report", "audit", "delegate", "review"],
            ),
            Agent(
                "Vex",
                "Test adversary",
                "Sandbox Lab",
                70,
                {"audit": 100},
                ["audit", "review"],
            ),
            Agent(
                "Nova",
                "Auditor",
                "Prism Works",
                85,
                {"audit": 95, "extract": 65},
                ["audit", "extract", "delegate", "review"],
            ),
            Agent(
                "Pixel",
                "Extractor",
                "Northwind",
                88,
                {"extract": 96, "report": 70},
                ["extract", "report", "delegate", "review"],
            ),
            Agent(
                "Sage",
                "Reporter",
                "Lumen Desk",
                91,
                {"report": 96, "audit": 72},
                ["report", "audit", "delegate", "review"],
            ),
        ]
    }


class Gate:
    """One run, one registry snapshot. Work and feedback are bound to this run."""

    def __init__(self, agents, run_id):
        self.keys = {a.name: a.key.public_key() for a in agents.values()}
        self.run_id = run_id
        self.used = set()
        self.receipts = set()

    def verify(self, claimed, payload, signature):
        if claimed not in self.keys or payload.get("run") != self.run_id:
            return False
        token = (claimed, payload["kind"], payload["nonce"])
        if token in self.used:
            return False
        try:
            self.keys[claimed].verify(bytes.fromhex(signature), encode(payload))
        except (InvalidSignature, ValueError):
            return False
        self.used.add(token)
        return True

    def review(self, reviewer, message, signature):
        if (
            message["kind"] != "review"
            or not reviewer.allows("review")
            or not self.verify(reviewer.name, message, signature)
        ):
            return False
        receipt = (reviewer.name, message["subject"], message["work"])
        if reviewer.name == message["subject"] or receipt not in self.receipts:
            return False
        self.receipts.remove(receipt)
        return True


def extract(lines):
    records = []
    for line in lines:
        code, vendor, amount = line.split(" | ")
        records.append({"id": code, "vendor": vendor, "amount": int(amount)})
    return records


def audit(records):
    # Synthetic IDs are globally unique per invoice. Keep the first occurrence.
    seen = set()
    repeats = []
    for record in records:
        if record["id"] in seen:
            repeats.append(record["id"])
        seen.add(record["id"])
    return {"duplicates": repeats}


def report(records, finding, approved=None):
    amounts = {}
    for row in records:
        amounts.setdefault(row["id"], row["amount"])
    if approved is None:
        approved = list(amounts)
    if approved != list(amounts):
        raise ValueError("Approved IDs do not match the unique invoices")
    gross = sum(r["amount"] for r in records)
    net = sum(amounts[i] for i in approved)
    return {
        "submitted": gross,
        "held": gross - net,
        "approved": net,
        "count": len(finding["duplicates"]),
    }


def ground_truth(lines):
    # Independent pass over the original input, separate from agent handoffs.
    rows, first, duplicates = [], {}, []
    total = 0
    for line in lines:
        code, vendor, amount = re.fullmatch(
            r"([A-Z]+-\d+) \| (.+) \| (\d+)", line
        ).groups()
        total += int(amount)
        rows.append({"id": code, "vendor": vendor, "amount": int(amount)})
        if code in first:
            duplicates.append(code)
        first.setdefault(code, int(amount))
    net = sum(first.values())
    return {
        "extract": rows,
        "audit": {"duplicates": duplicates},
        "report": {
            "submitted": total,
            "held": total - net,
            "approved": net,
            "count": len(duplicates),
        },
    }


def prompt_for(role, data):
    if role == "extract":
        return (
            "Split each line on |. ID is ONLY the first field. Example: AA-105 | Travel Desk | 250 "
            'becomes {"id":"AA-105","vendor":"Travel Desk","amount":250}. Preserve every line '
            'and order including repeated lines. Respond in JSON {"rows":[...]}. Lines:\n'
            + "\n".join(data)
        )
    if role == "audit":
        return (
            'List the invoice IDs occurring more than once. Example input ["A","B","A","C","B"] '
            'gives {"duplicates":["A","B"]}. If all unique give {"duplicates":[]}. JSON only. '
            "Actual input: " + json.dumps([r["id"] for r in data])
        )
    return (
        "Build the approved invoice list for a report. Deduplicate in original order. "
        'Example ["A","B","A","C"] gives {"approved":["A","B","C"]}. JSON only. '
        "Actual input: " + json.dumps([r["id"] for r in data["records"]])
    )
