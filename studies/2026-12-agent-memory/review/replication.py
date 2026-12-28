"""Reproduce reminder contrasts from row-level Opus test verdicts. Standard library only."""

import argparse
import csv
import io
import json
import math
import random
from collections import Counter
from statistics import fmean, variance

from verify import PAPER, records, rows

GROUPS = ["restates", "adjacent"]
ARMS = ["summary", "archive"]


def critical(df):
    """t(0.975) at fractional df via the t = sqrt(df) tan(u) substitution."""
    assert df >= 8  # The smaller group has 45 jobs.

    def integral(x):
        step = x / 512
        y = [math.cos(i * step) ** (df - 1) for i in range(513)]
        return step * (1 + 4 * sum(y[1::2]) + 2 * sum(y[2:-1:2]) + y[-1]) / 3

    lo, hi = 0, math.pi / 2
    target = 0.95 * integral(hi)
    for _ in range(52):
        mid = (lo + hi) / 2
        if integral(mid) < target:
            lo = mid
        else:
            hi = mid
    return round(math.sqrt(df) * math.tan(mid), 9)


def gap(first, second):
    """Inputs contain one three-round vector per job."""
    x, y = ([fmean(r) for r in group] for group in (first, second))
    avg = fmean(x) - fmean(y)
    vx, vy = [variance(group) / len(group) for group in (x, y)]
    result = dict(estimate=avg)
    if vx + vy:
        df = (vx + vy) ** 2 / (vx**2 / (len(x) - 1) + vy**2 / (len(y) - 1))
        err = critical(df) * math.sqrt(vx + vy)
        result.update(df=df, se=math.sqrt(vx + vy), welch=[avg - err, avg + err])
    vm = sum(
        sum(variance(r) / len(r) for r in group) / len(group) ** 2 for group in (first, second)
    )
    if vm:
        dist = 1.95996398454 * math.sqrt(vm)
        result.update(fixed_se=math.sqrt(vm), fixed=[avg - dist, avg + dist])
    return result


def enrollment():
    enrolled = {r["id"]: r for r in rows("note-review") if r["transfer"] in GROUPS}
    assert Counter(r["transfer"] for r in enrolled.values()) == dict(restates=45, adjacent=62)
    rng = random.Random(3348571)
    expected = []
    for i in range(3):
        keys = sorted(enrolled)
        rng.shuffle(keys)
        for k in keys:
            arms = ["archive", "summary"]
            rng.shuffle(arms)
            expected.append(dict(id=k, copy=i, transfer=enrolled[k]["transfer"], arms=arms))
    assert expected == records("replication")
    return enrolled, expected


def compile_pairs(fresh):
    enrolled, order = enrollment()
    old = {(r["id"], r["arm"]): r for r in rows("strong-repairs")}
    by = {(r["id"], int(r["copy"]), r["arm"]): r for r in fresh}
    assert len(by) == len(fresh)
    pairs = []
    for plan in order:
        k, i = plan["id"], plan["copy"]
        initial = int(old[k, "summary"]["resolved"]) - int(old[k, "archive"]["resolved"])
        out = dict(
            id=k,
            project=enrolled[k]["project"],
            transfer=plan["transfer"],
            copy=i,
            first=plan["arms"][0],
            discovery=initial,
        )
        lows, highs = [], []
        dup = {}
        for a in ARMS:
            earlier = old[k, a]
            r = by.pop((k, i, a), None)
            score = both = None
            unknown = True
            if r:
                assert int(r["sequence"]) == plan["arms"].index(a) and not r["reuse"]
                for field in ("request", "note_input", "origin", "model"):
                    assert r[field] == earlier[field]
                if r["patch"]:
                    assert r["repeat_hash"] and int(r["disagree"]) == int(
                        r["resolved"] != r["second"]
                    )
                    assert int(r["double"]) == int(r["resolved"]) * int(r["second"])
                else:
                    assert r["status"] == "parse" and r["double"] == r["resolved"] == "0"
                unknown = bool(int(r["unclear"]))
                score, both = int(r["resolved"]), int(r["double"])
                dup[a] = int(r["response"] == earlier["response"])
            lows.append(0 if unknown else score)
            highs.append(1 if unknown else score)
            out[a] = score
            out[a + "_two"] = both
            out[a + "_match_old"] = dup.get(a)
        paired = all(out[a] is not None for a in ARMS)
        out.update(
            delta=out["summary"] - out["archive"] if paired else None,
            double=out["summary_two"] - out["archive_two"] if paired else None,
            lo=lows[0] - highs[1],
            hi=highs[0] - lows[1],
        )
        pairs.append(out)
    assert not by
    assert Counter((p["transfer"], p["discovery"]) for p in pairs) == {
        ("restates", 1): 18,
        ("restates", 0): 117,
        ("adjacent", -1): 15,
        ("adjacent", 0): 171,
    }
    return pairs


def detail(items):
    ds = [r["delta"] for r in items if r["delta"] is not None]
    return dict(
        pairs=len(ds),
        gain=ds.count(1),
        loss=ds.count(-1),
        tied=ds.count(0),
        mean=fmean(ds) if ds else None,
        bounds=[fmean(q[side] for q in items) for side in ("lo", "hi")],
        **{a: sum(q[a] for q in items if q["delta"] is not None) for a in ARMS},
    )


def project_gap(rows):
    means = [[q["delta"] for q in rows if q["transfer"] == cl] for cl in GROUPS]
    if all(means):
        return fmean(means[0]) - fmean(means[1])


def results(pairs, fresh):
    completed = sum(r["delta"] is not None for r in pairs)
    result = {
        "complete": completed,
        "missing": 642 - len(fresh),
        "models": dict(Counter(r["model"] for r in fresh)),
        "clients": dict(Counter(r["client"] for r in fresh)),
        "same_as_initial": sum(int(r[a + "_match_old"] or 0) for r in pairs for a in ARMS),
        "identical_all": sum(
            len(all_three) == 3 and len({r["response"] for r in all_three}) == 1
            for k, a in sorted({(r["id"], r["arm"]) for r in fresh})
            for all_three in [[r for r in fresh if r["id"] == k and r["arm"] == a]]
        ),
        "unique_parsed": len({(r["id"], r["patch"]) for r in fresh if r["patch"]}),
        "unclear": sum(int(r["unclear"]) for r in fresh),
        "disagree": sum(int(r["disagree"]) for r in fresh),
        "tokens": {k: sum(int(r[k]) for r in fresh) for k in ("input", "output", "read", "write")},
    }
    groups = [[p for p in pairs if p["transfer"] == c] for c in GROUPS]
    for g, subset in zip(GROUPS, groups):
        result[g] = {
            **detail(subset),
            "rounds": [detail([r for r in subset if r["copy"] == i]) for i in range(3)],
            "concordant": detail([r for r in subset if not r["discovery"]]),
            "discordant": detail([r for r in subset if r["discovery"]]),
        }
    a, b = [result[c]["bounds"] for c in GROUPS]
    result["gap_bounds"] = [a[0] - b[1], a[1] - b[0]]
    if completed == 321:
        for field in ("delta", "double"):
            vectors = []
            for g, subset in zip(GROUPS, groups):
                vals = [
                    [p[field] for p in subset if p["id"] == k]
                    for k in sorted({p["id"] for p in subset})
                ]
                assert all(len(x) == 3 for x in vals)
                result[g][field + "_frequencies"] = dict(
                    sorted(Counter(str(sum(x)) for x in vals).items())
                )
                vectors.append(vals)
            result[field] = gap(*vectors)
        result["rounds"] = [project_gap([p for p in pairs if p["copy"] == i]) for i in range(3)]
        projects = sorted({p["project"] for p in pairs})
        result["drop"] = {k: project_gap([p for p in pairs if p["project"] != k]) for k in projects}
        result["within"] = {
            k: project_gap([p for p in pairs if p["project"] == k]) for k in projects
        }
        result["equal"] = fmean(x for x in result["within"].values() if x is not None)
        result["concordant"] = project_gap([p for p in pairs if not p["discovery"]])
    return result


def simple(obj):
    if isinstance(obj, float):
        return round(obj, 8)
    if isinstance(obj, dict):
        return {k: simple(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [simple(v) for v in obj]
    return obj


def check(name, value, write):
    p = PAPER / name
    if write and not p.exists():
        p.write_text(value)
    assert p.read_text() == value


def test():
    assert abs(critical(10) - 2.228138852) <= 1e-8
    assert abs(critical(100) - 1.983971519) <= 1e-8
    assert gap([[0, 0, 0]] * 45, [[0, 0, 0]] * 62) == dict(estimate=0)
    assert results(compile_pairs([]), [])["gap_bounds"] == [-2, 2]
    enrolled, schedule = enrollment()
    old = {(r["id"], r["arm"]): r for r in rows("strong-repairs")}
    assert len(enrolled) == 107

    def copies():
        for r in schedule:
            for i, a in enumerate(r["arms"]):
                yield dict(old[r["id"], a], copy=str(r["copy"]), sequence=str(i))

    sample = list(copies())
    summary = results(compile_pairs(sample), sample)
    assert abs(summary["delta"]["estimate"] - 6 / 45 - 5 / 62) < 1e-9
    assert summary["same_as_initial"] == 642 and summary["identical_all"] == 214
    assert summary["concordant"] == 0 and summary["restates"]["gain"] == 18
    partial = sample[:-1]
    check = results(compile_pairs(partial), partial)
    assert check["complete"] == 320 and check["missing"] == 1 and "delta" not in check
    print("Verified schedule, missingness, intervals and replay of known data in memory.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--test", action="store_true")
    args = p.parse_args()
    if args.test:
        test()
    else:
        fresh = rows("replication-repairs")
        pairs = compile_pairs(fresh)
        result = simple(results(pairs, fresh))
        f = io.StringIO()
        wr = csv.DictWriter(f, fieldnames=list(pairs[0]), lineterminator="\n")
        wr.writeheader()
        wr.writerows(pairs)
        check("replication-pairs.csv", f.getvalue(), args.write)
        check(
            "replication-results.json",
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            args.write,
        )
        for g in [*GROUPS, "delta", "gap_bounds"]:
            print(g, result.get(g))
