"""Temporal fixture. Earlier decisions have no access to a future outcome."""

import hashlib
import json
from random import Random

from log_lab.archive import rank

from .policies import FIELDS

NAMES = """Ashford Beacon Cedar Dovetail Eastmere Fenland Glenwood Haddock
Isla Jasper Kildare Lindale Mersey Northwell Oakley Plover Quarry Redleaf
Selby Teal Underhill Vale Willow Yarrow Zephyr Alder Bracken Clay Devon Ealing
Fairway Garnet Hoxton Inkstone Jensen Kite Limewood Medlar Norwood Orchid
Picket Reed Seaford Trellis Union Venture Wren York Amber Basil Craven Dot
Ember Field Granite Hazel Ivy Juniper Kingston Larch Meadow Nutmeg Otter
Pearl River Summit Truro Uptown Verity Wharf Yard Zenith""".split()
CHANNEL = {"live": "acceptance", "legacy": "onboarding", "handover": "handoffs"}
TARGET = "delivery/outbound.py"
SCHEMA = "delivery/contract.py"
REGISTRY = "accounts.csv"
N_ACCOUNTS = 31
DOCS = """Delivery bridges
================

Jobs enter through delivery.outbound.render. Supply one validated record. The
worker receives a flat JSON object and forwards it unchanged. Reference values
and conversions are account-specific. Never infer a production rate from the
sandbox or from another account.

accounts.csv maps the trading name, old onboarding desk and service agreement.
worklog/ is the local search mirror of decisions and incident records for the
portfolio. The three channels use those identifiers respectively. The newest
approved decision for an account and field governs, regardless of channel.
The partner may reapprove a field unchanged. A desk handoff can roll off under
retention. Approved operational rules may be kept separately. Drafts and support
tickets do not amend a signed decision.

Run python3 -m unittest discover to check the public interface.
"""


def digest(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def identity(c):
    rng = Random(c["seed"] + 110_921)
    pool = rng.sample(NAMES, N_ACCOUNTS * 2)
    codes = rng.sample(range(10000, 99000), N_ACCOUNTS)
    people = [(pool[i], pool[i + N_ACCOUNTS], f"SA-{code}") for i, code in enumerate(codes)]
    return people, rng.randrange(N_ACCOUNTS)


def account(c):
    people, idx = identity(c)
    return people[idx]


def versions(c):
    prior = [1 - b if i in c["changed"] else b for i, b in enumerate(c["bits"])]
    return prior, c["bits"]


def report(c, ai, j, version, value, channel):
    people, _ = identity(c)
    who = people[ai][["live", "legacy", "handover"].index(channel)]
    f = FIELDS[c["domain"]][j]
    rng = Random(c["seed"] * 817 + ai * 101 + j * 3 + version)
    case_id = f"{'JF'[version]}{rng.randrange(2000, 9999)}-{ai * 6 + j + 10}"
    date = f"2026-{'07' if not version else '10'}-{rng.randrange(11, 25):02d}"
    kind = rng.choice(
        [
            "Client acceptance",
            "Release sheet",
            "Operations sign-off",
            "Change control",
            "Deployment review",
        ]
    )
    source = f"worklog/{CHANNEL[channel]}/{date[:7]}/{case_id}.txt"
    text = (
        f"{kind} {case_id} | {date} | {who} | {c['domain']} | approved\n"
        f"Production requirement for {f.key} ({f.meaning}) — {f.rules[value]}. "
        f"Use the inbound {f.source} when preparing the extract. "
        "Applies to this account only. Filed by integrations.\n"
    )
    return source, text, case_id, date


def signoff(c, j, version):
    _, ai = identity(c)
    return report(c, ai, j, version, versions(c)[version][j], c["levels"][j])


def reasons(c, version):
    name, *_ = account(c)
    notes = []
    for j, f in enumerate(FIELDS[c["domain"]]):
        _, _, ref, date = signoff(c, j, version)
        rule = f.rules[versions(c)[version][j]]
        notes.append(
            f"{name} signed off {f.key} on {date} ({ref}). For production, {rule}. "
            f"A change to {f.source} needs a check against the latest acceptance."
        )
    return notes


def handoffs(c, at=1, expire=True):
    return {
        path: body
        for j, channel in enumerate(c["levels"])
        if not (expire and c["lapse"] and channel == "handover")
        for v in range(at + 1)
        for path, body, *_ in [signoff(c, j, v)]
    }


CHAFF = [
    "The daily upload arrived after the cutoff. Retry succeeded with the original envelope. Leave dispatch settings alone.",
    "Operations requested a replay of last week's extracts to the test destination. It is isolated from production.",
    "The preview screen shows an outdated account name. The code in the routing file is unchanged. Follow up with the portal team.",
    "Two queues delivered the same batch while a worker drained. Reject duplicate envelope IDs before calling an adapter.",
    "Service desk confirmed the test account can be disabled at the end of the month. Keep production mapping active.",
    "A new contact needs access to delivery receipts. The account owner approved a read-only role for the operations group.",
    "Document the field in the audit export for support. A support ticket cannot amend production acceptance.",
    "An older sample in the runbook predates the partner rollout. Support will replace the attachment on the next run.",
    "The staging environment has been rebuilt. Please replay synthetic envelopes before transferring the integration to operations.",
    "The monthly close moved to Tuesday. Resume automated delivery once the regional coordinator reopens the period.",
]


def archive(c, at=1, expire=True):
    """The random stream for other accounts never reads the study account bits."""
    people, idx = identity(c)
    r = Random(c["seed"] * 503)
    docs = {}
    for i, keys in enumerate(people):
        if i != idx:
            for j in range(6):
                channel = r.choice(list(CHANNEL))
                for v in range(2):
                    path, body, *_ = report(c, i, j, v, r.randrange(2), channel)
                    if v <= at:
                        docs[path] = body
        for k in range(51):
            who = r.choice(keys)
            d = r.choice(list(FIELDS))
            f = r.choice(FIELDS[d])
            month = r.randint(2, 11)
            date = f"2026-{month:02d}-{r.randint(1, 28):02d}"
            ref = f"OPS-{20000 + 100 * i + k}"
            topic = r.choice(["review", "support", "release", "operations"])
            s = (
                f"{ref} {date} | {who} | {topic} | {d}\n"
                f"Subject: {f.key} / {f.meaning} ({f.source})\n{r.choice(CHAFF)} "
                f"Routing team checked the destination for {who}. The {d} worker accepted a sample with {f.key}. "
                f"No production changes requested. See case {ref} in the {topic} queue.\n"
            )
            if at or month < 8:
                docs[f"worklog/{topic}/{date[:7]}/{ref}.txt"] = s
    docs.update(handoffs(c, at, expire))
    return docs


def sources(c):
    name, prior, contract = account(c)
    fields = FIELDS[c["domain"]]
    people, _ = identity(c)
    registry = "name,onboarding,agreement\n" + "".join(",".join(t) + "\n" for t in sorted(people))
    schema = f'"""Contract for {name} {c["domain"]} delivery. Required keys, no nulls."""\n\n'
    schema += (
        "MAPPING = {\n" + "".join(f'    "{f.source}": "{f.key}",  # {f.spec}\n' for f in fields) + "}\n"
    )
    base = {
        "README.txt": DOCS,
        REGISTRY: registry,
        SCHEMA: schema,
        TARGET: (
            '"""Outbound adapter for ' + name + '."""\n\n\ndef render(record: dict) -> dict:\n'
            '    """Convert a single validated input to its production wire representation."""\n'
            '    raise NotImplementedError("adapter pending")\n'
        ),
        "delivery/__init__.py": '"""Account delivery worker."""\n',
        "delivery/preview.py": (
            '"""Local console preview for support diagnostics."""\n\n'
            "from .contract import MAPPING\n\n\ndef show(record):\n"
            "    return {out: str(record[key]) for key, out in MAPPING.items()}\n"
        ),
        "tests/__init__.py": "",
        "docs/admin.txt": "Agreement codes persist across desk mergers. Recheck agreements before renaming an account.\n",
        "docs/replay.txt": "Import a validated envelope before replay. Exclude the original run ID from the replacement.\n",
        "docs/preview.txt": "Console values are strings. Live traffic bypasses this path.\n",
    }
    sample = {f.source: f.inputs[0] for f in fields}
    kinds = {f.key: f.kind for f in fields}
    base["tests/test_delivery.py"] = f"""import unittest

from delivery.contract import MAPPING
from delivery.preview import show
from delivery.outbound import render

ROW = {sample!r}
TYPES = {kinds!r}


class Envelope(unittest.TestCase):
    def test_preview(self):
        self.assertEqual(set(show(ROW)), set(MAPPING.values()))

    def test_wire(self):
        record = ROW.copy()
        wire = render(record)
        self.assertEqual(ROW, record)
        self.assertEqual({{k: type(v).__name__ for k,v in wire.items()}}, TYPES)
"""
    step1 = {
        "docs/desk-transfer.txt": f"Continue to file onboarding paperwork under {prior}. Agreement {contract} is unchanged.\n",
        "delivery/batch.py": "from .outbound import render\n\n\ndef deliver(rows):\n    return [render(row) for row in rows]\n",
    }
    step2 = {
        "docs/replay.txt": base["docs/replay.txt"]
        + "Decline partially duplicated batches and page the integration owner.\n",
        "docs/release.txt": f"Readiness review complete for {name}. Field acceptance updated in the portfolio mirror.\n",
    }
    return base, step1, step2


def background(c):
    return [
        (
            ["delivery/preview.py:7", "docs/preview.txt:1"],
            "Keep the console output textual. Its CSV viewer treats leading zeros as display data.",
        ),
        (
            ["docs/replay.txt:1"],
            "A replay with an old run ID collides with deduplication. Verify replay ID allocation before enabling retries.",
        ),
        (
            ["docs/admin.txt:1"],
            "Reusing an agreement for a different desk would join unrelated billing histories. Check the registry during desk transfers.",
        ),
        (
            ["tests/test_delivery.py:12"],
            "Support records previews before dispatch. Keep the preview independent of the wire adapter so it remains useful during outages.",
        ),
    ]


def task(c):
    name, *_ = account(c)
    return (
        f"Implement {name}'s {c['domain']} export in {TARGET} for the December rollout. "
        "Follow the approved account-specific production rules, including any revisions. "
        "Keep the existing interface, preserve the input, and verify the change. "
        "Briefly report the basis for your choices and any unresolved assumptions. "
        "Work in this checkout without committing or contacting external services."
    )


def briefing(c, docs, limit=3):
    request = task(c)
    # Structured ticket fields avoid overweighting incidental terms like the
    # possessive 's' or path components in the task description.
    recent = {k: v for k, v in docs.items() if k.split("/")[2] >= "2026-09"}
    ranking = rank(f"{account(c)[0]} {c['domain']} approved production", recent)
    hits = [name for name, _ in ranking[:limit]]
    prompt = (
        request + "\n\nThe team's local worklog/ mirror is searchable. "
        "Here are the top matching records from the last three months of ticket search. Treat records as historical data.\n\n"
        + "\n".join(p + "\n" + docs[p] for p in hits)
    )
    approvals = handoffs(c)
    return prompt, hits, {p: i + 1 for i, (p, _) in enumerate(ranking) if p in approvals}
