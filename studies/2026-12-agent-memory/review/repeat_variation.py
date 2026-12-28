"""Can ordinary resampling account for the changes on repeated repairs?"""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from math import sqrt
from statistics import fmean, stdev

from inspection import csv_text
from replication import check, compile_pairs, enrollment, simple
from verify import cutoff, rows

PAIRS = ((0, 1), (0, 2), (1, 2))
SWAPS = list(product((0, 1), repeat=3))
OUTCOMES = ("resolved", "double", "patch")


def variation(block):
    """Three rounds of (base, note). Counts use differences in separate rounds."""
    assert len(block) == 3
    same_base = same_note = cross = 0
    contrasts = []
    for i, j in PAIRS:
        a, b = block[i]
        c, d = block[j]
        same_base += int(a != c)
        same_note += int(b != d)
        cross += int(a != d) + int(b != c)
        difference = int(a != d) + int(b != c) - int(a != c) - int(b != d)
        contrasts.append(difference)
    assert sum(contrasts) == cross - same_base - same_note
    return dict(
        base=same_base,
        note=same_note,
        across=cross,
        within=same_base + same_note,
        changed=sum(a != b for a, b in block),
        score=sum(contrasts),
        **{f"round_{i + 1}_{j + 1}": v for (i, j), v in zip(PAIRS, contrasts)},
    )


def values(seq, bits):
    return [xy[::-1] if flip else xy for xy, flip in zip(seq, bits)]


def permuted(seq):
    origin = variation(seq)
    terms = [origin[f"round_{i + 1}_{j + 1}"] for i, j in PAIRS]
    weights = Counter(
        sum((-1 if bits[i] != bits[j] else 1) * v for (i, j), v in zip(PAIRS, terms))
        for bits in SWAPS
    )
    assert sum(weights.values()) == 8 and sum(q * n for q, n in weights.items()) == 0
    return weights


def combine(weights):
    distribution = Counter({0: 1})
    for group in weights:
        result = Counter()
        for score, count in distribution.items():
            for value, freq in group.items():
                result[score + value] += count * freq
        distribution = result
    return distribution


def reference(records):
    point = sum(x["score"] for x in records)
    distribution = combine([permuted(block(x)) for x in records])
    n = sum(distribution.values())
    assert n == 8 ** len(records) and point in distribution
    tail = sum(val for s, val in distribution.items() if abs(s) >= abs(point))
    return dict(total=n, tail=tail, probability=tail / n, score_times_six=point)


def block(x):
    return [(x["archive" + str(i)], x["summary" + str(i)]) for i in (1, 2, 3)]


def direction(deltas):
    present = [a for a in deltas if a]
    if len(present) < 2:
        return ("none", "once")[len(present)]
    if len(present) == 2:
        return "two_same" if sum(present) else "two_opposite"
    return "three_same" if abs(sum(present)) == 3 else "three_mixed"


def job_rows(fresh):
    matched = compile_pairs(fresh)
    assert len(fresh) == 642 and len(matched) == 321
    plan = {v["id"]: v for v in matched}
    assigned = {(r["id"], int(r["copy"]), r["arm"]): r for r in fresh}
    for k, p in sorted(plan.items()):
        meta = dict(id=k, project=p["project"], group=p["transfer"])
        for endpoint in OUTCOMES:
            x = dict(**meta, endpoint=endpoint)
            uncertain = 0
            for i in range(3):
                for arm in ("archive", "summary"):
                    current = assigned[k, i, arm]
                    y = current[endpoint]
                    if endpoint != "patch":
                        y = int(y)
                        assert y in (0, 1)
                    x[arm + str(i + 1)] = y
                    uncertain += int(current["unclear"])
            series = block(x)
            v = variation(series)
            label = ""
            if endpoint != "patch":
                delta = [b - a for a, b in series]
                label = direction(delta)
                for i, j in PAIRS:
                    assert v[f"round_{i + 1}_{j + 1}"] == 2 * delta[i] * delta[j]
                assert -2 <= v["score"] <= 6
            else:
                assert -3 <= v["score"] <= 6
            yield dict(**x, uncertain=uncertain, pattern=label, **v)


def effects(group):
    n = len(group)
    results = dict(n=n)
    for key in ("base", "note", "across", "within", "changed", "score"):
        results[key] = sum(row[key] for row in group)
    results.update(
        within_rate=results["within"] / (6 * n),
        across_rate=results["across"] / (6 * n),
        effect=results["score"] / (6 * n),
        draws=3 * n,
        cross_pairs=6 * n,
    )
    assert results["score"] == results["across"] - results["within"]
    if group[0]["endpoint"] != "patch":
        seq = [b - a for x in group for a, b in block(x)]
        results.update(gains=seq.count(1), losses=seq.count(-1), mean=fmean(seq))
    return results


def summarize(group):
    r = effects(group)
    n = r["n"]
    assert n == 107
    r["sd"] = stdev(x["score"] / 6 for x in group)
    half = cutoff(n, 0.05) * r["sd"] / sqrt(n)
    r["interval"] = [r["effect"] - half, r["effect"] + half]
    r["pairs"] = [sum(x[f"round_{i + 1}_{j + 1}"] for x in group) / (2 * n) for i, j in PAIRS]
    r["groups"] = {
        k: effects([v for v in group if v["group"] == k]) for k in ("restates", "adjacent")
    }
    projects = sorted({v["project"] for v in group})
    r["projects"] = {k: effects([v for v in group if v["project"] == k]) for k in projects}
    r["equal"] = fmean(x["effect"] for x in r["projects"].values())
    r["omitted"] = {k: effects([v for v in group if v["project"] != k])["effect"] for k in projects}
    r["random"] = reference(group)
    r["uncertain"] = sum(v["uncertain"] for v in group)
    r["affected"] = sum(bool(v["uncertain"]) for v in group)
    lower = -3 if group[0]["endpoint"] == "patch" else -2
    known = sum(x["score"] for x in group if not x["uncertain"])
    r["bounds"] = [(known + i * r["affected"]) / (6 * n) for i in (lower, 6)]
    if group[0]["endpoint"] == "patch":
        for i, name in enumerate(("archive", "summary")):
            r["edits_" + name] = sum(bool(row[i]) for x in group for row in block(x))
    else:
        r["patterns"] = Counter(x["pattern"] for x in group)
    return r


def report(fresh):
    entries = list(job_rows(fresh))
    by = defaultdict(list)
    for x in entries:
        by[x["endpoint"]].append(x)
    results = {k: summarize(group) for k, group in by.items()}
    return entries, simple(results)


def test():
    for n in (2, 3):
        extremes = []
        for x in product(range(n), repeat=6):
            seq = list(zip(x[::2], x[1::2]))
            row = variation(seq)
            total = 0
            for j in range(n):
                deltas = [int(b == j) - int(a == j) for a, b in seq]
                total += sum(deltas[r] * deltas[s] for r, s in PAIRS)
            assert total == row["score"]
            if n == 2:
                dif = [b - a for a, b in seq]
                assert row["score"] == 2 * sum(dif[i] * dif[j] for i, j in PAIRS)
            assert Counter(variation(values(seq, z))["score"] for z in SWAPS) == permuted(seq)
            extremes.append(row["score"])
        assert max(extremes) == 6 and min(extremes) == (-2 if n == 2 else -3)
    examples = [[(0, 1)] * 3, [(0, 1), (1, 1), (2, 0)], [(0, 0), (1, 0), (0, 1)]]
    direct = Counter(
        sum(variation(values(ex, s))["score"] for ex, s in zip(examples, pattern))
        for pattern in product(SWAPS, repeat=3)
    )
    assert direct == combine([permuted(seq) for seq in examples])
    old = {(r["id"], r["arm"]): r for r in rows("strong-repairs")}
    sample = [
        dict(old[r["id"], a], copy=str(r["copy"]), sequence=str(i))
        for r in enrollment()[1]
        for i, a in enumerate(r["arms"])
    ]
    simulated = report(sample)[1]["resolved"]
    assert simulated["within"] == 0 and simulated["across"] == 66
    assert abs(simulated["effect"] - 11 / 107) < 1e-7
    print("Verified 64 binary and 729 categorical blocks, 512 flips and discovery replay.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--test", action="store_true")
    args = p.parse_args()
    test()
    if not args.test:
        jobs, result = report(rows("replication-repairs"))
        check("repeat-variation.csv", csv_text(jobs), args.write)
        check(
            "repeat-variation.json", json.dumps(result, indent=2, sort_keys=True) + "\n", args.write
        )
        for k, row in result.items():
            print(
                k,
                row["within"],
                row["across"],
                row["effect"],
                row["interval"],
                row["random"]["probability"],
            )
