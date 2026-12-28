"""Common summaries. The observation unit is a history, with one paired score."""

import csv
import json
from collections import Counter
from statistics import mean, median

from .design import ROOT
from .score import stable
from .statistics import contrast, estimate, weighted

DEST = ROOT / "paper"
UNITS = ("input", "read", "write", "output")
RATES = {
    "reference": (0.1, 5, 1.25),
    "fast_cache": (0.05, 5, 1.25),
    "flat_cache": (1, 5, 1),
    "raw": (1, 1, 1),
    "low_output": (0.1, 2, 1.25),
    "high_output": (0.1, 10, 1.25),
}


def data(name):
    with (DEST / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def lines_of(name):
    with (DEST / (name + ".jsonl")).open() as f:
        return [json.loads(line) for line in f if line.strip()]


def write_summary(name, result):
    text = json.dumps(result, allow_nan=False, sort_keys=True, indent=2) + "\n"
    stable(DEST / (name + ".json"), text)


def bundle(rows, key):
    by = {}
    for r in rows:
        by.setdefault(key(r), []).append(r)
    return by


def number(k):
    return lambda x: float(x[k])


def totals(rows):
    if not rows:
        return dict(n=0)
    values = [cost(x) for x in rows]
    return dict(
        n=len(rows),
        counts={k: sum(int(x[k]) for x in rows) for k in UNITS},
        mean_units=mean(values),
        median_units=median(values),
    )


def cost(x, scenario="reference"):
    return weighted({k: int(x[k]) for k in UNITS}, *RATES[scenario])


def costs(pairs, identical=0):
    # Identical states contribute a known zero contrast and no absolute-cost observation.
    actual = [(x, y) for x, y in pairs if x is not None]
    assert identical == len(pairs) - len(actual)
    result = dict(
        n=len(pairs),
        identical=identical,
        treatment=totals([x for x, _ in actual]),
        comparator=totals([y for _, y in actual]),
    )
    for name in [*UNITS, *RATES]:
        fn = number(name) if name in UNITS else lambda x: cost(x, name)
        dif = [fn(x) - fn(y) for x, y in actual] + [0] * identical
        info = estimate(dif, bounded=False)
        if actual:
            base = mean(fn(y) for _, y in actual)
            value = mean(fn(x) for x, _ in actual)
            info.update(
                treatment_observed=value,
                comparator_observed=base,
                change_observed=value / base - 1 if base > 0 else None,
            )
        result[name] = info
    return result


def observed(pairs, alpha=0.05, groups=None):
    """Use zero change for equal states without assigning artificial marginal outcomes."""
    valid = [(a, b) for a, b in pairs if a is not None]
    assert all((a is None) == (b is None) for a, b in pairs)
    n = len(pairs) - len(valid)
    adjusted = [(a, b) if a is not None else (0, 0) for a, b in pairs]
    summary = contrast(adjusted, alpha, groups=groups)
    summary.update(identical=n, observed_pairs=len(valid))
    if n:
        summary.pop("treatment")
        summary.pop("comparator")
        if valid:
            summary.update(
                observed_treatment=mean(x for x, _ in valid),
                observed_comparator=mean(y for _, y in valid),
            )
    return summary


def results_with_missing(n, diffs):
    """Identification bounds if unobserved differences are anywhere in [-1, 1]."""
    assert 0 <= len(diffs) <= n and all(abs(x) <= 1 + 1e-10 for x in diffs)
    width = n - len(diffs)
    return dict(
        total=n,
        available=len(diffs),
        lower=(sum(diffs) - width) / n,
        upper=(sum(diffs) + width) / n,
    )


def operational(rows):
    out = totals(rows)
    for f in (
        "attempt",
        "failed",
        "denied",
        "hook_returns",
        "shell_or_tool_search",
        "explicit",
        "writes",
        "truncated",
        "proposed",
        "tools",
        "schema_named",
        "submitted",
        "timed",
    ):
        if rows and f in rows[0]:
            out[f] = dict(total=sum(int(r[f]) for r in rows), any=sum(int(r[f]) > 0 for r in rows))
    if rows and "submitted" in rows[0] and "timed" in rows[0]:
        out["missing_mark"] = sum(int(s["submitted"]) and not int(s["timed"]) for s in rows)
    if rows and "logged" in rows[0]:
        out["versions"] = dict(Counter(x["logged"] for x in rows))
        out["clients"] = dict(Counter(x["client"] for x in rows))
    return out


def check():
    a = dict(input=7, write=2, read=10, output=1)
    b = dict(input=5, write=1, read=10, output=1)
    out = costs([(None, None), (a, b), (b, a)], 1)
    assert out["reference"]["mean"] == 0 and out["input"]["tied"] == 1
    assert abs(cost(a) - cost(b) - 3.25) < 1e-10
    out = observed([(None, None), (1, 0), (1, 0), (0, 0)], 0.025)
    assert out["mean"] == 0.5 and "comparator" not in out and out["observed_treatment"] == 2 / 3
    assert observed([(None, None)] * 64)["upper"] > 0
    assert results_with_missing(4, [1, 0])["lower"] == -0.25


if __name__ == "__main__":
    check()
