"""Post hoc cost of composing one J handoff. Reuse is a hypothetical extrapolation."""

import argparse
import json
from math import ceil, sqrt
from statistics import fmean, stdev

from threads import check
from verify import cutoff, load, rows

RATES = {
    "reference": (1, 0.1, 1.25, 5),
    "fast_cache": (1, 0.05, 1.25, 5),
    "flat_cache": (1, 1, 1, 5),
    "raw": (1, 1, 1, 1),
    "low_output": (1, 0.1, 1.25, 2),
    "high_output": (1, 0.1, 1.25, 10),
}
UNITS = ("input", "read", "write", "output")


def interval(v):
    mid = fmean(v)
    radius = stdev(v) * cutoff(len(v), 0.05) / sqrt(len(v))
    return dict(mean=mid, lower=mid - radius, upper=mid + radius, n=len(v))


def subtract(x, y):
    assert len(x) == len(y)
    return [a - b for a, b in zip(x, y)]


def estimate(totals, rate, frame, readers, authors, sub):
    names = ("archive", "source", "summary", "writer")
    costs = {}
    for a in names:
        values = [authors[k] if a == "writer" else readers[k, a] for k in frame]
        costs[a] = [sum(int(row[t]) * w for t, w in zip(UNITS, RATES[rate])) for row in values]
        if not sub and rate == "reference":
            c = totals["writers"] if a == "writer" else totals["readers"][a]
            assert abs(c["mean_units"] - fmean(costs[a])) < 1e-7
            assert c["counts"] == {t: sum(int(row[t]) for row in values) for t in UNITS}
    full = [r + w for r, w in zip(costs["summary"], costs["writer"])]
    report = dict(n=len(frame), mean={k: fmean(v) for k, v in costs.items()}, one=fmean(full))
    for b in ("archive", "source"):
        saving = subtract(costs[b], costs["summary"])
        result = totals["comparisons"]["summary_minus_" + b]["cost"][rate]
        if not sub:
            assert abs(fmean(saving) + result["mean"]) < 1e-7
        # One author per eligible issue, even on abstention. Equal reuse across issues.
        w = costs["writer"]
        cross = fmean(w) / fmean(saving) if fmean(saving) > 0 else None
        by_count = {i: interval([x * i - y for x, y in zip(saving, w)]) for i in (1, 2, 4, 8, 16)}
        win = [
            int(readers[k, "summary"]["resolved"]) - int(readers[k, b]["resolved"]) for k in frame
        ]
        margins = {
            p: interval([s - u + p * v for s, u, v in zip(saving, w, win)])
            for p in (0, 50000, 200000)
        }
        assert margins[0] == by_count[1]
        report[b] = dict(
            gain=win.count(1),
            loss=win.count(-1),
            reader_saving=interval(saving),
            cost_saved=by_count,
            one_margin=margins,
            ratio=cross,
            first=ceil(cross) if cross else None,
        )
    return report


def audit():
    authors = {r["id"]: r for r in rows("triage-writers")}
    readers = {(r["id"], r["arm"]): r for r in rows("triage-repairs")}
    assert len(authors) == 114 and len(readers) == 342
    totals = load("triage-results")
    for k, row in authors.items():
        assert readers[k, "summary"]["note_input"] == row["memo"]
        assert readers[k, "source"]["note_input"] == row["origin"]
        assert int(row["abstain"]) == int(
            readers[k, "summary"]["request"] == readers[k, "archive"]["request"]
        )
        if int(row["abstain"]):
            assert all(
                readers[k, "archive"][field] == readers[k, "summary"][field] for field in UNITS
            )
    output = {tag: estimate(totals, tag, sorted(authors), readers, authors, False) for tag in RATES}
    for lab, value in [("longer", True), ("shorter", False)]:
        keys = sorted(k for k, r in authors.items() if (int(r["source_tokens"]) > 460) == value)
        output[lab] = estimate(totals, "reference", keys, readers, authors, True)
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    result = audit()
    check("triage-cost.json", json.dumps(result, indent=2, sort_keys=True) + "\n", a.write)
    for name, r in result.items():
        print(
            name,
            r["n"],
            "one",
            round(r["one"]),
            "first",
            r["source"]["first"],
            "mean savings for one use",
            round(r["source"]["one_margin"][0]["mean"]),
        )
