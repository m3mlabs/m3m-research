"""Check how much the paired patch difference depends on seeds and task families."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from fractions import Fraction
from itertools import combinations_with_replacement
from math import factorial, prod
from pathlib import Path

from .evidence import OTHER
from .measure import paired
from .run import SEEDS, filename, read, save
from .workspace import ROOT

FAMILIES = {
    "quota": ["quota"],
    "settlement": ["parallel"],
    "provision": ["provision"],
    "receivers": ["legacy", "upgrade"],
    "setup": ["diagnostics"],
}


def central_range(ways):
    """Weighted quantiles at 2.5 and 97.5 percent, conditional on a defined value."""
    size = sum(ways.values())
    if not size:
        return None

    def percentile(numerator):
        cumulative = 0
        for k, n in sorted(ways.items()):
            cumulative += n
            if 40 * cumulative >= numerator * size:
                return k

    return [percentile(1), percentile(39)]


def resample(deltas):
    """Exact percentiles of the empirical distribution over whole seed blocks."""
    if not deltas:
        raise ValueError("Empty contrast")
    ways = Counter({0: 1})
    for _ in deltas:
        next_counts = Counter()
        for total, n in ways.items():
            for d in deltas:
                next_counts[total + d] += n
        ways = next_counts
    size = len(deltas) ** len(deltas)
    assert sum(ways.values()) == size

    return central_range(ways)


def percent_saved(before, after, indices):
    """Compare ratios of total time to total passes. Count unsuccessful attempts."""
    left_ms, left_pass = map(sum, zip(*(before[i] for i in indices)))
    right_ms, right_pass = map(sum, zip(*(after[i] for i in indices)))
    if not left_pass or not right_pass or not left_ms:
        return None
    return 100 * (1 - Fraction(right_ms * left_pass, left_ms * right_pass))


def cost_range(before, after):
    if len(before) != len(after) or not before:
        raise ValueError("Expected paired, nonempty blocks")
    n = len(before)
    counts = Counter()
    # Only 6,435 multisets for eight blocks. Weight by the corresponding
    # number of ordered samples, including blocks with no passing patches.
    for group in combinations_with_replacement(range(n), n):
        ways = factorial(n) // prod(factorial(x) for x in Counter(group).values())
        counts[percent_saved(before, after, group)] += ways
    assert sum(counts.values()) == n**n
    missing = counts.pop(None, 0)
    interval = central_range(counts)
    estimate = percent_saved(before, after, range(n))
    return dict(
        saved_percent=None if estimate is None else round(float(estimate), 3),
        central_range=None if interval is None else [round(float(x), 3) for x in interval],
        undefined=missing,
        samples=n**n,
    )


def workflow_costs(folder):
    """Charge one review per assigned implementation, even when the mem was discarded."""
    measured = {}
    for policy in ("empty", "standard", "guided"):
        root = folder / ("guidance" if policy == "guided" else "pilot")
        for case in OTHER:
            original = "legacy" if case == "upgrade" else case
            for i in range(len(SEEDS)):
                w = read(root / filename(original, "writer", i))
                r = read(root / filename(case, "empty" if policy == "empty" else "actual", i))
                assert r["index"] == w["index"] == i
                ms = sum(round(x["seconds"] * 1000) for x in (w, r))
                measured[policy, case, i] = (ms, int(r["grade"]["pass"]))

    def blocks(policy, cases):
        return [tuple(map(sum, zip(*(measured[policy, c, i] for c in cases)))) for i in range(len(SEEDS))]

    results = {}
    for name, cases in [("maintenance", OTHER), ("searchable", OTHER[1:])]:
        report = results[name] = {}
        for policy in ("empty", "standard"):
            value = cost_range(blocks(policy, cases), blocks("guided", cases))
            omit = {}
            for family, siblings in FAMILIES.items():
                rest = [c for c in cases if c not in siblings]
                if len(rest) < len(cases):
                    change = percent_saved(
                        blocks(policy, rest), blocks("guided", rest), range(len(SEEDS))
                    )
                    omit[family] = round(float(change), 3) if change is not None else None
            report["guided vs " + policy] = dict(**value, omit_percent=omit)
    return results


def load(folder):
    data = {}
    with (folder / "facts/arrivals.csv").open() as stream:
        for row in csv.DictReader(stream):
            tag = row["design"] + "-" + row["arm"]
            key = (tag, row["case"], int(row["block"]))
            if key in data or any(row[k] not in ("True", "False") for k in ("passed", "final")):
                raise ValueError("Invalid arrival table")
            ok = row["passed"] == "True"
            data[key] = dict(seed=int(row["seed"]), saved=ok, submitted=ok and row["final"] == "True")
    return data


def compare(data, old, new, cases, metric):
    left, right = [], []
    changes = {}
    for case in cases:
        group = []
        for i in range(1, len(SEEDS) + 1):
            a, b = data[old, case, i], data[new, case, i]
            assert a["seed"] == b["seed"]
            left.append(a[metric])
            right.append(b[metric])
            group.append(int(b[metric]) - int(a[metric]))
        changes[case] = group
    by_block = [sum(block) for block in zip(*changes.values())]
    result = paired(left, right)
    assert result["delta"] == sum(by_block)
    omit = {}
    for family, siblings in FAMILIES.items():
        rest = [d for case, group in changes.items() if case not in siblings for d in group]
        if len(rest) < len(left):
            omit[family] = dict(delta=sum(rest), n=len(rest))
    return dict(**result, by_block=by_block, central_range=resample(by_block), omit=omit)


def analyze(folder, full=True):
    pairs = [
        ("initial-empty", "initial-actual"),
        ("initial-empty", "initial-reference"),
        ("initial-empty", "initial-inline"),
    ]
    if full:
        pairs += [
            ("initial-empty", "guided-actual"),
            ("initial-actual", "guided-actual"),
            ("initial-empty", "initial-pointer"),
            ("initial-pointer", "initial-reference"),
            ("countdown-empty", "countdown-pointer"),
            ("countdown-empty", "countdown-reference"),
            ("countdown-pointer", "countdown-reference"),
            *[("initial-" + k, "countdown-" + k) for k in ("empty", "pointer", "reference")],
        ]
    data = load(folder)
    results = {
        scope: {
            new + " vs " + old: {
                metric: compare(data, old, new, cases, metric) for metric in ("saved", "submitted")
            }
            for old, new in pairs
        }
        for scope, cases in [("maintenance", OTHER), ("searchable", OTHER[1:])]
    }
    if full:
        results["workflow_seconds_per_pass"] = workflow_costs(folder)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--primary-only", action="store_true")
    args = p.parse_args()
    save(args.results / "facts/sensitivity.json", analyze(args.results, not args.primary_only))
