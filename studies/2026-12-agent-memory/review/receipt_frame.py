"""Old worklog, current worklog and two ways to keep the same decision."""

import re
from random import Random

if __package__:
    from .ratify_frame import DOMAINS, expired, packet, validate
else:
    from ratify_frame import DOMAINS, expired, packet, validate


N = 640
ARMS = ("archive", "current", "repeat", "obsolete", "gap", "preserve", "copy", "filter", "focus")
LOOKUP = {
    "current": "confirmed",
    "repeat": "quote",
    "obsolete": "old",
    "preserve": "confirmed",
    "copy": "quote",
    "filter": "confirmed",
}
ORDERS = ("document_first", "summary_first")
EMPTY = "No records at these lines."
WORK = "Signed decisions found in worklog/ for this account, one result per returned field"
HEADING = "m3m lookup for the two outstanding mappings\n"


def history(i):
    seed = 91285033 + 31 * i
    rng = Random(seed)
    channels = ["live", "legacy", "handover"]
    levels = channels * 2
    rng.shuffle(levels)
    changed = sorted(
        rng.choice([j for j, v in enumerate(levels) if v == channel]) for channel in channels
    )
    return dict(
        id=f"h{i:03d}",
        seed=seed,
        domain=DOMAINS[i % 8],
        lapse=True,
        levels=levels,
        changed=changed,
        bits=[rng.randrange(2) for _ in levels],
    )


def population():
    return {q["id"]: q for q in map(history, range(N))}


def schedule():
    rng = Random(41579242)
    disp = {}
    for j in range(8):
        pool = list(ORDERS) * 40
        rng.shuffle(pool)
        for i, t in enumerate(pool):
            disp[i * 8 + j] = t
    seq = 0
    for block in range(0, N, 8):
        group = list(range(block, block + 8))
        rng.shuffle(group)
        for i in group:
            q = history(i)
            names = list(ARMS)
            rng.shuffle(names)
            for name in names:
                seq += 1
                yield dict(
                    id=q["id"],
                    seq=seq,
                    domain=q["domain"],
                    arm=name,
                    seed=q["seed"] + 520000,
                    display=disp[i],
                )


def copy_text(doc):
    assert doc.endswith("\n") and doc.count("\n") == 2
    return doc[:-1].replace("\n", " ")


def message(d, name, display):
    assert name in ARMS and display in ORDERS
    msgs = packet(d, "missing")
    intro = msgs[1]["content"].split("\n\nSigned decisions found in worklog/")[0]
    papers = [] if name == "focus" else list(d["retained"])
    if name != "filter":
        papers.extend(d["july"] if name in ("gap", "preserve", "copy") else d["expired"])
    lookup = d[LOOKUP[name]] if name in LOOKUP else EMPTY
    pieces = [WORK + "\n" + "\n".join(v.strip() for v in sorted(papers)), HEADING + lookup]
    if display == "summary_first":
        pieces.reverse()
    msgs[1]["content"] = "\n\n".join([intro, *pieces])
    return msgs


def verify_display(q, d):
    validate(q, d)
    assert len(d["july"]) == 2 and len(set(d["expired"] + d["july"] + d["retained"])) == 8
    for k in ("old", "confirmed", "quote"):
        assert d[k].count("(confirmed)") == 2 and " token=" not in d[k]
    changed = []
    for j, name, now, old in zip(expired(q), d["keys"], d["expired"], d["july"]):
        site = f"at delivery/contract.py:{4 + j} (confirmed)\n  "
        assert site + copy_text(now) in d["quote"]
        assert site in d["old"]
        assert "Production requirement for " + name + " (" in old
        pat = r"(J\d{4}-\d+) \| (2026-07-\d{2}) \| (SA-\d+) \| (\w+) \| approved"
        ref, date, who, domain = re.search(pat, old).groups()
        assert (who, domain) == (d["account"][2], q["domain"])
        assert f"{name} on {date} ({ref})" in d["old"]
        a, b = (x.split(" — ")[1].split(". Use the inbound")[0] for x in (old, now))
        assert a in d["old"] and b in d["confirmed"]
        if a != b:
            changed.append(j)
    assert changed == sorted(set(expired(q)) & set(q["changed"]))
    for order in ORDERS:
        group = {a: message(d, a, order)[1]["content"] for a in ARMS}
        assert len(set(group.values())) == len(ARMS)
        for k, src in LOOKUP.items():
            if k == "filter":
                continue
            base = group["gap" if k in ("preserve", "copy") else "archive"]
            assert group[k] == base.replace(EMPTY, d[src])
        for k, text in group.items():
            expected = 2 if k == "focus" else 4 if k == "filter" else 6
            assert text.count(WORK) == text.count(HEADING) == 1
            assert (text.index(WORK) < text.index(HEADING)) == (order == "document_first")
            raw = text.partition(WORK)[2].split(HEADING)[0]
            assert raw.count(" | approved") == expected
            for doc in d["retained"]:
                assert (doc.strip() in raw) == (k != "focus")
            for older, newer in zip(d["july"], d["expired"]):
                earlier = k in ("gap", "preserve", "copy")
                assert (older.strip() in raw) == earlier
                assert (newer.strip() in raw) == (not earlier and k != "filter")
                if k == "gap":
                    assert newer.split(" | ")[0].split()[-1] not in text
