"""Recreate release transitions and paired two-session margins under stated losses."""

import argparse
import hashlib
import json
from collections import Counter
from math import sqrt
from statistics import fmean, stdev

if __package__:
    from .release_check import consistent, kg, status
    from .verify import PAPER, cutoff, rows
else:
    from release_check import consistent, kg, status
    from verify import PAPER, cutoff, rows

ARMS = ("routine", "named")
OUTCOMES = ("good", "wrong", "blocked")


def cost(r):
    return sum(
        float(r[k]) * s for k, s in zip(("input", "read", "write", "output"), (1, 0.1, 1.25, 5))
    )


def paired(rows_):
    return {kg(r): r for r in rows_}


def load():
    folders = PAPER.parent / "paper_lab"
    probes = paired(rows("continuity-gates"))
    repo_tests = {r["id"]: r["test_hash"] for r in rows("original-checks")}
    for key, filename in (("runner", "release_check.py"), ("wrapper", "continuity_gate.py")):
        digest = hashlib.sha256((folders / filename).read_bytes()).hexdigest()
        assert {s[key] for s in probes.values()} == {digest}
    writer = paired(rows("ownership-writers"))
    reader = paired(rows("continuity-sessions"))
    answers = paired(rows("continuity-answers"))
    assert len(probes) == len(rows("continuity-gates"))
    assert probes.keys() == reader.keys() == answers.keys() <= writer.keys()
    out = {}
    for key, check in probes.items():
        r, w = reader[key], writer[key]
        assert (
            check["test_hash"] == repo_tests[r["id"]] and check["receipt"] == r["submission_hash"]
        )
        assert r["start"] == w["start"] and r["writer"] == w["session_hash"]
        stable = all(check[k] == check["repeat_" + k] for k in ("preview", "wire"))
        out[key] = dict(
            public=stable and check["preview"] == check["wire"] == "1",
            stable=stable,
            start=w["start"],
            category=answers[key]["category"],
            correct=int(r["resolved"]),
            cost=cost(r) + cost(w),
        )
    return out


def interval(xs):
    avg = fmean(xs)
    item = dict(mean=avg)
    if len(xs) >= 2 and stdev(xs):
        radius = cutoff(len(xs), 0.05) * stdev(xs) / sqrt(len(xs))
        item.update(lower=avg - radius, upper=avg + radius)
    return item


def compare(cells, group, hold):
    delta_cost, delays, errors, gains = [], [], [], []
    joint = Counter()
    results = {}
    for k in group:
        x, y = [cells[k, a] for a in ARMS]
        b, t = [status(r, "public", hold) for r in (x, y)]
        joint[b, t] += 1
        delta_cost.append(y["cost"] - x["cost"])
        delays.append((t == "blocked") - (b == "blocked"))
        errors.append((t == "wrong") - (b == "wrong"))
        gains.append((t == "good") - (b == "good"))
    for arm in ARMS:
        pool = [cells[k, arm] for k in group]
        states = [status(r, "public", hold) for r in pool]
        results[arm] = dict(
            **{s: states.count(s) for s in OUTCOMES}, tokens=fmean(r["cost"] for r in pool)
        )
    matrix = {s: {t: joint[s, t] for t in OUTCOMES} for s in OUTCOMES}
    assert all(a + b + c == 0 for a, b, c in zip(delays, errors, gains))
    report = dict(
        n=len(group),
        arms=results,
        matrix=matrix,
        extra_cost=interval(delta_cost),
        change_blocked=interval(delays),
        change_wrong=interval(errors),
        change_correct=interval(gains),
    )
    for wrong in (50000, 200000):
        xs = [-c - 50000 * d - wrong * e for c, d, e in zip(delta_cost, delays, errors)]
        if wrong == 50000:
            assert all(abs(v - (g * 50000 - c)) < 1e-7 for v, g, c in zip(xs, gains, delta_cost))
        assert (
            abs(fmean(xs) + fmean(delta_cost) + 50000 * fmean(delays) + wrong * fmean(errors))
            < 1e-6
        )
        report["margin_" + str(wrong)] = interval(xs)
    return report


def all_trials(cells):
    ids = sorted({k for k, a in cells if all((k, b) in cells for b in ARMS)})
    out = dict(
        unpaired=len(cells) - len(ids) * 2,
        absent=128 - len(cells),
        unstable=sum(not c["stable"] for c in cells.values()),
    )
    for hold in ("", "Q", "QW"):
        result = {}
        for name in ("all", "capture", "upkeep"):
            group = [k for k in ids if name == "all" or cells[k, "routine"]["start"] == name]
            if group:
                result[name] = compare(cells, group, hold)
        out[hold or "none"] = result
    return out


def verify_cases():
    cells = {}
    for i, (b, t) in enumerate((("Q", "N"), ("W", "N"), ("N", "P"), ("P", "W"))):
        for a, label in zip(ARMS, (b, t)):
            cells[i, a] = dict(
                public=not (i == 0 and a == "routine"),
                correct=int(a == "named" or i == 2),
                category=label,
                stable=True,
                start="upkeep" if i % 2 else "capture",
                cost=50000 if a == "named" else 40000,
            )
    result = all_trials(cells)
    assert result["none"]["all"]["margin_50000"]["mean"] == 27500
    assert result["none"]["all"]["margin_200000"]["mean"] == 102500
    assert result["QW"]["all"]["arms"]["named"]["blocked"] == 1
    assert result["Q"]["all"]["arms"]["routine"]["blocked"] == 1
    assert result["none"]["capture"]["matrix"]["blocked"]["good"] == 1
    print("Gate, caveat and cost check passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    verify_cases()
    if not args.check:
        result = all_trials(load())
        dest = PAPER / "continuity-costs.json"
        if args.write and not dest.exists():
            dest.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
        consistent(result, json.loads(dest.read_text()))
        print(
            "Missing",
            result["absent"],
            "Unpaired",
            result["unpaired"],
            "Unstable",
            result["unstable"],
        )
        for k, q in result["none"].items():
            print(k, q["arms"], q["margin_200000"])
