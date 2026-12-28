"""Test how often a reader changes unit with the acceptance record, one vote per job."""

import argparse
import json
from collections import Counter
from statistics import fmean

from converter_mistakes import eq, mapping
from ratification import digest, outcome, rounded
from ratify_frame import DOMAINS, expired, signature
from sensitivity import group_check
from threads import check
from ticket_paths import emit_table
from unit_frame import ARMS, FIELDS, ORDERS, N, message, population, schedule
from unit_frame import check as documents
from verify import infer, records

JOBS = population()
ROUTES = {
    "plain": ("plain", "plain"),
    "zero": ("zero", "zero"),
    "mem": ("count", "amount"),
    "index": ("index_count", "index_amount"),
}
CONTRASTS = [
    ("zero", "mem"),
    ("plain", "mem"),
    ("zero", "plain"),
    ("plain", "index"),
    ("index", "mem"),
]
WORLD = ("count", "amount")


def preflight():
    packets = {d["id"]: d for d in records("units-packets")}
    tests = {t["id"]: t for t in records("units-checks")}
    controls = {r["id"]: r for r in records("units-controls")}
    assert list(packets) == list(tests) == list(JOBS)
    assert list(controls) == list(JOBS)[:8]
    for k, q in JOBS.items():
        d, t = packets[k], tests[k]
        documents(q, d, t)
        assert set(t["packets"]) == set(ARMS)
        for i in expired(q):
            f = FIELDS[q["domain"]][i]
            func = mapping(f["rules"][q["bits"][i]])[1]
            for j, inp in enumerate(t["inputs"]):
                expected = func(inp[f["source"]])
                assert eq(t["original"][j][f["key"]], expected)
                if i == q["position"]:
                    expected *= q["size"]
                assert eq(t["after"][j][f["key"]], expected)
        if k in controls:
            rec = controls[k]
            assert rec["domain"] == q["domain"]
            for label in ("original", "after"):
                assert (
                    digest([dict(wire=b, exact=True, mutation=False) for b in t[label]])
                    == rec[label]
                )
            assert digest([dict(error="NotImplementedError")] * 72) == rec["fail"]
    queue = records("units-plan")
    assert len(queue) == len({t["request_hash"] for t in queue}) == N * len(ARMS)
    assert len({t["prompt"] for t in queue}) == len(queue)
    earlier = {
        r["request_hash"]
        for name in ("ratify", "supersession", "receipts")
        for r in records(name + "-plan")
    }
    for r, job in zip(queue, schedule()):
        assert all(r[v] == val for v, val in job.items())
        k, arm = r["id"], r["arm"]
        task = message(packets[k], arm, r["display"])
        assert signature(task) == r["request_hash"] == tests[k]["packets"][arm]
        assert r["request_hash"] not in earlier and 0 < r["tokens"] <= 6144
    mix = Counter((t["arm"], t["domain"], t["display"]) for t in queue)
    assert len(mix) == 8 * 2 * len(ARMS) and set(mix.values()) == {12}
    return queue, tests


def grade(entry, plan, t):
    row = outcome("qwen", entry, plan, t)
    q = JOBS[row["id"]]
    row.update(display=plan["display"], size=q["size"], direction=q["direction"])
    for old, new in [
        ("resolved", "count"),
        ("delayed", "amount"),
        ("wrong", "count_wrong"),
        ("future_wrong", "amount_wrong"),
        ("first_eight", "count_eight"),
    ]:
        row[new] = row.pop(old)
    tag = "unusable" if row["status"] == "program" else row["status"]
    pattern = "unscored"
    peer = False
    if row["form"]:
        other, j = t["amended"], q["position"]
        field = FIELDS[q["domain"]][j]
        out = [z["wire"] for z in entry["observations"]]
        (name,) = set(t["original"][0]) - {other}
        peer = all(eq(a[name], b[name]) for a, b in zip(out, t["original"]))
        seen = [a[other] for a in out]
        fn = mapping(field["rules"][1 - q["bits"][j]])[1]
        opposite = [fn(v[field["source"]]) for v in t["inputs"]]
        options = {
            "count": [a[other] for a in t["original"]],
            "amount": [a[other] for a in t["after"]],
            "count_reversed": opposite,
            "amount_reversed": [v * q["size"] for v in opposite],
        }
        assert len({tuple(a[:8]) for a in options.values()}) == 4
        pattern = next((key for key, values in options.items() if seen == values), "other")
        assert row["count"] == int(peer and pattern == "count")
        assert row["amount"] == int(peer and pattern == "amount")
        tag = pattern if peer else pattern + "_peer_error"
    return dict(**row, state=tag, pattern=pattern, peer=int(peer))


def category(r, world):
    if not r["form"]:
        return r["state"]
    if r[world]:
        return "correct"
    if r["pattern"] == world:
        return "other_field"
    if r["pattern"] == world + "_reversed":
        return "opposite_rounding"
    if r["pattern"] == "other":
        return "unexplained"
    return "wrong_unit"


def stats(v, domains):
    if not v:
        return dict(n=0)
    result = dict(n=len(v), mean=fmean(v), differences=Counter(str(float(x)) for x in v))
    if len(v) >= 2:
        result.update(infer(v, 0.05))
    if len(set(domains)) > 1:
        result["groups"] = group_check(v, domains)
    return result


def bounds(index, k, route, which=None):
    codes = ROUTES[route]
    if which is None and route in ("plain", "zero") and (k, route) not in index:
        return (0.0, 0.5)
    partial = [index.get((k, c), {}).get(w) for w, c in zip(WORLD, codes) if which in (None, w)]
    ans = tuple(fmean(fill if x is None else x for x in partial) for fill in (0, 1))
    if route in ("plain", "zero") and which is None:
        assert ans[1] <= 0.5
    return ans


def compare(index, cases, a, b, which=None):
    values, domains, lo, hi = [], [], [], []
    for k in cases:
        low = bounds(index, k, a, which)
        high = bounds(index, k, b, which)
        lo.append(high[0] - low[1])
        hi.append(high[1] - low[0])
        if lo[-1] == hi[-1]:
            values.append(lo[-1])
            domains.append(JOBS[k]["domain"])
    est = stats(values, domains)
    if len(values) == len(cases):
        assert est["mean"] == fmean(lo) == fmean(hi)
    return dict(estimate=est, range=[fmean(lo), fmean(hi)], missing=len(cases) - len(values))


def joint(index, cases, route):
    a, b = ROUTES[route]
    table, outcomes = Counter(), Counter()
    for k in cases:
        if (k, a) not in index or (k, b) not in index:
            continue
        x, y = index[k, a], index[k, b]
        table[str(x["count"]) + str(y["amount"])] += 1
        outcomes[category(x, "count") + "/" + category(y, "amount")] += 1
    if a == b:
        assert table["11"] == 0
    return dict(available=sum(table.values()), cells=table, outcomes=outcomes)


def score(index, cases, arm):
    sample = [index[k, arm] for k in cases if (k, arm) in index]
    counts = {
        k: sum(r[k] for r in sample)
        for k in (
            "form",
            "count",
            "amount",
            "count_wrong",
            "amount_wrong",
            "input",
            "output",
            "unstable",
        )
    }
    return dict(
        n=len(sample),
        **counts,
        states=Counter(r["state"] for r in sample),
        scores={w: Counter(category(r, w) for r in sample) for w in WORLD},
    )


def analyze(rows):
    index = {(r["id"], r["arm"]): r for r in rows}
    assert len(rows) == len(index)
    display = {r["id"]: r["display"] for r in schedule()}
    out = {}
    for name in ("all", *ORDERS, *DOMAINS):
        cases = [k for k, t in JOBS.items() if name in ("all", display[k], t["domain"])]
        out[name] = dict(
            planned=len(cases),
            pairs={
                a + "_" + b: {w or "mean": compare(index, cases, a, b, w) for w in (None, *WORLD)}
                for a, b in CONTRASTS
            },
            joint={k: joint(index, cases, k) for k in ROUTES},
            arms={arm: score(index, cases, arm) for arm in ARMS},
        )
    return rounded(dict(calls=len(rows), scheduled=N * len(ARMS), summaries=out))


def test():
    cases = list(JOBS)
    k = cases[0]
    assert bounds({}, k, "plain") == (0, 0.5)
    example = {(k, "count"): {"count": 1}}
    assert bounds(example, k, "mem") == (0.5, 1)
    assert compare(example, cases, "zero", "mem")["range"] == [(1 - N) * 0.5 / N, 1]
    example[k, "zero"] = dict(count=1, amount=0)
    example[k, "amount"] = dict(amount=1)
    t = compare(example, cases, "zero", "mem")
    assert t["estimate"]["mean"] == 0.5 and t["missing"] == N - 1
    assert compare(example, [k], "zero", "mem", "count")["range"] == [0, 0]
    assert compare(example, [k], "zero", "mem", "amount")["range"] == [1, 1]


def run(a):
    test()
    queue, tests = preflight()
    print(N, "cases", len(queue), "calls", max(q["tokens"] for q in queue), "maximum")
    if a.inputs:
        return
    responses = records("units-evidence")
    assert 0 < len(responses) <= len(queue)
    assert len(responses) == len({r["receipt"] for r in responses})
    items = [grade(x, q, tests[q["id"]]) for x, q in zip(responses, queue)]
    emit_table("units-sessions", items, a.write)
    r = analyze(items)
    check("units-results.json", json.dumps(r, sort_keys=True, indent=2) + "\n", a.write)
    for k, t in r["summaries"]["all"]["pairs"].items():
        e = t["mean"]["estimate"]
        print(k, *[e.get(h) for h in ("n", "mean", "lower", "upper", "sign_flip")])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", action="store_true")
    p.add_argument("--write", action="store_true")
    run(p.parse_args())
