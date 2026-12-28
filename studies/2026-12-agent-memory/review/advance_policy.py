"""Can bounded selection at write time anticipate any later use of the change?"""

import argparse
import json
import math
from collections import Counter, defaultdict
from itertools import combinations
from statistics import pvariance

if __package__:
    from .advance import FIRST, LIMITS, POLICIES, PRINCIPAL, YEAR_STOP, verified
    from .advance_frame import frame
    from .advance_labels import late
    from .citation_labels import labelled
    from .citation_patches import receipts
else:
    from advance import FIRST, LIMITS, POLICIES, PRINCIPAL, YEAR_STOP, verified
    from advance_frame import frame
    from advance_labels import late
    from citation_labels import labelled
    from citation_patches import receipts

KEYS = tuple(k + str(n) for k in POLICIES for n in LIMITS)


def inputs(data):
    chosen = labelled(data[0])
    recent = late(data)
    claims = receipts("cited-access")
    labels = {(r["project"], r["pos"], r["old_pos"]): r for r in chosen + recent}
    assert len(labels) == 1421
    assignments = defaultdict(list)
    for x in data[0] + data[1]:
        assignments[x["project"]].append(x)
    pool = {}
    cases = []
    for row, d, options in verified():
        name = row["project"]
        totals = Counter()
        for opt in options.values():
            totals.update(opt)
        pool[name] = dict(n=len(options), **{k: totals[k] for k in KEYS})
        for x in assignments.pop(name, []):
            i, j = x["pos"], x["old_pos"]
            later = int(x["date"] >= YEAR_STOP)
            lab = labels.pop((name, i, j), {})
            assert later or lab
            claim = claims.pop((x["later"], x["earlier"]), None)
            if claim:
                assert not later and int(claim["index"]) == lab["index"]
            c = options.get(j, {})
            cases.append(
                dict(
                    project=name,
                    later=x["later"],
                    earlier=x["earlier"],
                    pos=i,
                    old_pos=j,
                    new=later,
                    index=lab.get("index", 0),
                    grade=lab.get("grade", ""),
                    decision=lab.get("decision", 0),
                    reason=lab.get("reason", 0),
                    consequence=lab.get("consequence", 0),
                    claim=int(bool(claim)),
                    gap=int(bool(claim) and claim["ordinary"] == "0"),
                    days=x["lag"] // 86400,
                    intervening=x["intervening"],
                    before=int(x["old_date"] < FIRST),
                    eligible=int(bool(c)),
                    **{k: c.get(k, 0) for k in KEYS},
                )
            )
    assert not labels and not claims and not assignments
    assert len(cases) == 768 + 1403
    return pool, cases


def groups(cases):
    part = {"pairs": [r for r in cases if r["new"]]}
    for k, v in (("early", 0), ("late", 1)):
        sample = [r for r in cases if r["new"] == v and r["index"]]
        real = [r for r in sample if r["decision"]]
        part[k + "_sample"] = sample
        part[k] = real
        part[k + "_undo"] = [r for r in sample if r["grade"][0] == "B"]
        part[k + "_reason"] = [r for r in real if r["reason"]]
        part[k + "_effect"] = [r for r in real if r["consequence"]]
        part[k + "_both"] = [r for r in real if r["reason"] and r["consequence"]]
        part[k + "_older"] = [r for r in real if r["days"] >= 365]
        part[k + "_long"] = [r for r in real if r["intervening"] >= 100]
        for code, term in zip("FCK", ("fix", "revision", "precedent")):
            part[k + "_" + term] = [r for r in real if r["grade"][0] == code]
        part[k + "_outside"] = [r for r in real if r["project"] != "django/django"]
    for k in ("gap", "claim"):
        part[k] = [r for r in part["early"] if r[k]]
    assert [len(part[k]) for k in ("early", "late", "gap", "claim")] == [384, 247, 22, 50]
    return part


def reference(n, m, weights):
    """Mean and variance of a fixed-size random subset's total in one repository."""
    assert 0 <= m <= n and len(weights) <= n
    if n < 2:
        return m * sum(weights), 0
    s = sum(weights)
    return m * s / n, m * (n - m) / (n - 1) * (sum(k * k for k in weights) / n - (s / n) ** 2)


def assess(pool, rows):
    eligible = [r for r in rows if r["eligible"]]
    by = defaultdict(Counter)
    for r in eligible:
        by[r["project"]][r["old_pos"]] += 1
    result = dict(
        n=len(rows),
        before=sum(r["before"] for r in rows),
        eligible=len(eligible),
        sources=len({(r["project"], r["old_pos"]) for r in rows}),
        candidates=sum(len(v) for v in by.values()),
        choices={},
    )
    for k in KEYS:
        x = dict(offers=sum(v[k] for v in pool.values()))
        hits = [r for r in eligible if r[k]]
        x["hits"] = len(hits)
        x["unique"] = len({(r["project"], r["old_pos"]) for r in hits})
        for unit in ("uses", "sources"):
            means, variances = [], []
            for name, v in sorted(by.items()):
                weights = list(v.values()) if unit == "uses" else [1] * len(v)
                m, var = reference(pool[name]["n"], pool[name][k], weights)
                means.append(m)
                variances.append(var)
            x[unit] = dict(
                mean=round(math.fsum(means), 5), sd=round(math.sqrt(math.fsum(variances)), 5)
            )
        result["choices"][k] = x
    return result


def test():
    for x in ([], [3], [1, 1], [4, 3, 1, 1, 0, 0, 0]):
        for m in range(len(x) + 1):
            exact = [sum(y) for y in combinations(x, m)]
            mean, v = reference(len(x), m, [i for i in x if i])
            assert abs(sum(exact) / len(exact) - mean) < 1e-10
            assert abs(pvariance(exact) - v) < 1e-10


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    test()
    volumes, rows = inputs(frame())
    result = {k: assess(volumes, v) for k, v in groups(rows).items()}
    emit_table("advance-policy", rows, a.write)
    check("advance-yield.json", json.dumps(result, indent=2, sort_keys=True) + "\n", a.write)
    for k in ("late", "late_outside", "early", "claim", "gap"):
        d = result[k]
        print(k, d["n"], d["eligible"], d["choices"][PRINCIPAL])
