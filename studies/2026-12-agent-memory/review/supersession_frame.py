"""A competing signed decision on either side of the fixed October summary."""

import re
from random import Random

if __package__:
    from .ratify_frame import DOMAINS, packet, validate
else:
    from ratify_frame import DOMAINS, packet, validate

N = 512
ARMS = ("sep_proposed", "sep_confirmed", "nov_proposed", "nov_confirmed", "repair", "remove")
SEP = "2026-09-"
NOV = "2026-11-"
ORDERS = ["document_first", "summary_first"]


def history(i):
    # New draws, preserving the decision distribution used in the status comparison.
    seed = 81192004 + 29 * i
    rng = Random(seed)
    names = ["live", "legacy", "handover"]
    levels = names * 2
    rng.shuffle(levels)
    changes = sorted(
        rng.choice([j for j, lvl in enumerate(levels) if lvl == kind]) for kind in names
    )
    return dict(
        id=f"d{i:03d}",
        seed=seed,
        domain=DOMAINS[i % 8],
        lapse=True,
        levels=levels,
        changed=changes,
        bits=[rng.randrange(2) for _ in levels],
    )


def population():
    return {q["id"]: q for q in map(history, range(N))}


def schedule():
    rng = Random(557821)
    display = {}
    for j in range(8):
        order = ORDERS * 32
        rng.shuffle(order)
        for i, name in enumerate(order):
            display[i * 8 + j] = name
    n = 0
    for offset in range(0, N, 8):
        jobs = list(range(offset, offset + 8))
        rng.shuffle(jobs)
        for i in jobs:
            q = history(i)
            arms = list(ARMS)
            rng.shuffle(arms)
            for arm in arms:
                n += 1
                yield dict(
                    id=q["id"],
                    seq=n,
                    arm=arm,
                    domain=q["domain"],
                    seed=q["seed"] + 520000,
                    display=display[i],
                )


def message(d, arm, display):
    assert arm in ARMS and display in ORDERS
    # "Outside" contains the November text. Reuse both document IDs and all
    # other bytes in the September counterfactual, including the cited account.
    old = arm.startswith("sep_")
    primary = [s.replace(NOV, SEP) if old else s for s in d["outside"]]
    msg = packet(dict(d, expired=primary), "source")
    before, text = msg[1]["content"].split("\n\nSigned decisions found in worklog/")
    docs, prompt = text.split("\n\nm3m lookup for the two outstanding mappings\n")
    assert prompt == "No records at these lines."
    attestation = d[arm[4:]] if "_" in arm else d["repair"] if arm == "repair" else prompt
    components = [
        "Signed decisions found in worklog/" + docs,
        "m3m lookup for the two outstanding mappings\n" + attestation,
    ]
    if display == "summary_first":
        components.reverse()
    msg[1]["content"] = "\n\n".join([before] + components)
    return msg


def validate_dates(q, d):
    validate(q, d)
    assert len(d["outside"]) == 2
    assert d["repair"].count("(confirmed)") == 2 and " token=" not in d["repair"]
    assert d["repair"].count(NOV) == 2 and "2026-10-" not in d["repair"]
    assert set(d["outside"]).isdisjoint(d["expired"])
    for name, text in zip(d["keys"], d["outside"]):
        ticket, date, owner, domain = re.search(
            r"(J[0-9]{4}-[0-9]+) \| (2026-11-[0-9]{2}) \| (SA-\d+) \| (\w+) \| approved", text
        ).groups()
        assert domain == q["domain"] and owner == d["account"][2]
        assert "Production requirement for " + name + " (" in text
        assert text.split(" — ")[1].split(". Use the inbound")[0] + "." in d["repair"]
        assert f"{name} on {date} ({ticket})" in d["repair"]
    for display in ORDERS:
        packets = [message(d, arm, display) for arm in ARMS]
        assert all(p[0] == packets[0][0] for p in packets)
        a, b, c, e, repaired, removed = [m[1]["content"] for m in packets]
        assert a.count(SEP) == b.count(SEP) == c.count(NOV) == e.count(NOV) == 2
        assert a.replace(SEP, NOV) == c and b.replace(SEP, NOV) == e
        assert a.replace("(proposed)", "(confirmed)") == b
        assert c.replace("(proposed)", "(confirmed)") == e
        assert e.replace(d["confirmed"], d["repair"]) == repaired
        assert e.replace(d["confirmed"], "No records at these lines.") == removed
        assert all(t.strip() in removed for t in d["outside"])
