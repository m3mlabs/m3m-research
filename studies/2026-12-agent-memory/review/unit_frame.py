"""One nonzero example disambiguates the receiver, leaving rounding to the agreement."""

import re
from random import Random

if __package__:
    from .ratify_frame import DOMAINS, expired
    from .receipt_frame import EMPTY, HEADING, ORDERS, WORK
    from .receipt_frame import message as view
    from .verify import load
else:
    from ratify_frame import DOMAINS, expired
    from receipt_frame import EMPTY, HEADING, ORDERS, WORK
    from receipt_frame import message as view
    from verify import load

N = 192
ARMS = ("plain", "zero", "count", "amount", "index_count", "index_amount")
FIELDS = load("behavior-key")["fields"]


def history(i):
    seed = 101125917 + 37 * i
    rng = Random(seed)
    domain = DOMAINS[i % 8]
    fields = FIELDS[domain]
    (where,) = [j for j, f in enumerate(fields) if f["rules"][0].startswith("send ")]
    channels = ["live", "legacy", "handover"]
    levels = channels * 2
    rng.shuffle(levels)
    first = levels.index("handover")
    if levels[where] != "handover":
        levels[first], levels[where] = levels[where], levels[first]
    changed = sorted(rng.choice([j for j, v in enumerate(levels) if v == c]) for c in channels)
    bits = [rng.randrange(2) for _ in levels]
    rule = fields[where]["rules"][bits[where]]
    size, direction = re.search(r"blocks of (\d+) input units, rounding (up|down)", rule).groups()
    return dict(
        id=f"z{i:03d}",
        seed=seed,
        domain=domain,
        levels=levels,
        lapse=True,
        changed=changed,
        bits=bits,
        position=where,
        direction=direction,
        size=int(size),
    )


def population():
    return {c["id"]: c for c in map(history, range(N))}


def schedule():
    rng = Random(23001737)
    order = {}
    for j in range(8):
        pool = list(ORDERS) * 12
        rng.shuffle(pool)
        for i, s in enumerate(pool):
            order[i * 8 + j] = s
    seq = 0
    for block in range(0, N, 8):
        heads = list(range(block, block + 8))
        rng.shuffle(heads)
        for i in heads:
            c, choices = history(i), list(ARMS)
            rng.shuffle(choices)
            for arm in choices:
                seq += 1
                yield dict(
                    id=c["id"],
                    domain=c["domain"],
                    seq=seq,
                    arm=arm,
                    seed=c["seed"] + 520000,
                    display=order[i],
                )


def contract(q):
    return (
        f"charges accrue in blocks of {q['size']} input units, "
        f"rounding {q['direction']} to a whole block"
    )


def sample(q, packet, key, n):
    f = FIELDS[q["domain"]][q["position"]]
    x = 0 if key == "zero" else n * q["size"]
    y = n if key == "count" else x
    return (
        f"For {packet['account'][0]} under {packet['ref']} on {packet['date']}, "
        f"the receiver accepted {f['key']} = {y} when {f['source']} = {x}."
    )


def message(d, arm, display):
    assert arm in ARMS and display in ORDERS
    messages = view(d, "archive", display)
    text = messages[1]["content"]
    assert text.count(HEADING + EMPTY) == 1
    if arm.startswith("index_"):
        target = d["expired"][d["which"]].strip()
        assert text.count(target) == 1
        text = text.replace(target, target + "\n" + d["samples"][arm[6:]])
    elif arm != "plain":
        text = text.replace(HEADING + EMPTY, HEADING + d["records"][arm])
    messages[1]["content"] = text
    return messages


def check(q, d, t):
    fs = FIELDS[q["domain"]]
    j = q["position"]
    assert q["id"] == t["id"] == d["id"]
    assert d["domain"] == q["domain"] and expired(q)[d["which"]] == j
    assert t["amended"] == fs[j]["key"] and t["amended"] in d["keys"]
    assert d["keys"] == [fs[k]["key"] for k in expired(q)]
    assert len(t["inputs"]) == len(t["original"]) == len(t["after"]) == 72
    assert len({tuple(sorted(x.items())) for x in t["inputs"]}) == 72
    n = d["multiple"]
    numbers = [x[fs[j]["source"]] for x in t["inputs"]]
    assert all(m * q["size"] in numbers for m in range(3, n)) and n >= 3
    assert n * q["size"] not in numbers and n * q["size"] != n
    for field in expired(q):
        f = fs[field]
        bit = q["bits"][field]
        for i, (inp, a, b) in enumerate(zip(t["inputs"], t["original"], t["after"])):
            if i < 8:
                v = f["results"][bit][f["inputs"].index(inp[f["source"]])]
                assert a[f["key"]] == v and type(a[f["key"]]) is type(v)
            if field != j:
                assert a[f["key"]] == b[f["key"]]
                continue
            u, rem = divmod(inp[f["source"]], q["size"])
            expected = u + int(q["direction"] == "up" and rem > 0)
            assert (a[f["key"]], b[f["key"]]) == (expected, expected * q["size"])
    assert t["original"][:8] != t["after"][:8]
    assert len(d["retained"]) == 4 and len(d["expired"]) == 2
    original = d["expired"][d["which"]]
    assert all(v in original for v in (d["date"], d["ref"], d["account"][2], contract(q)))
    assert f"-> {fs[j]['key']} (int), billing quantity" in d["schema"].splitlines()[j + 3]
    for k in ("count", "amount", "zero"):
        text = sample(q, d, k, n)
        assert d["samples"][k] == text
        site = f"delivery/contract.py:{j + 4} (confirmed)"
        assert d["records"][k] == (
            f"1 mem at 1 span in delivery/contract.py\n\n[1] at {site}\n  {text}"
        )
    for disp in ORDERS:
        bodies = {a: message(d, a, disp)[1]["content"] for a in ARMS}
        assert len(set(bodies.values())) == 6
        for arm, text in bodies.items():
            assert text.count(" | approved") == 6 and text.count(contract(q)) == 1
            assert all(x.strip() in text for x in d["expired"] + d["retained"])
            assert (text.index(WORK) < text.index(HEADING)) == (disp == "document_first")
            for k, value in d["samples"].items():
                assert text.count(value) == int(arm in (k, "index_" + k))
        for prefix in ("", "index_"):
            k = fs[j]["key"]
            old = f"accepted {k} = {n} when"
            new = f"accepted {k} = {n * q['size']} when"
            assert bodies[prefix + "count"].replace(old, new) == bodies[prefix + "amount"]
