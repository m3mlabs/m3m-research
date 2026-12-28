"""Exploratory concentration check after seeing costs. No changes to scores or selection."""

import argparse
from collections import Counter
from statistics import fmean, median

from ticket_paths import emit_table
from tickets import clean, measure
from triage_cost import RATES, UNITS
from verify import load, rows

PAIRS = {
    "tickets": (("summary", "archive"), ("source", "archive"), ("summary", "source")),
    "unmarked": (
        ("preserved", "absent"),
        ("linked", "available"),
        ("available", "absent"),
        ("preserved", "available"),
        ("linked", "preserved"),
    ),
}
WRITTEN = {"summary", "preserved", "linked"}


def cents(row):
    # All four weights are multiples of 0.05. Keep exact integer differences.
    return sum(int(row[k]) * round(100 * w) for k, w in zip(UNITS, RATES["reference"]))


def match(panel, plus, minus):
    writers = {r["id"]: r for r in rows("triage-writers")}
    trials = {(r["id"], r["arm"]): r for r in rows(panel + "-sessions")}
    assert len(writers) == 114
    for k, w in sorted(writers.items()):
        a, b = trials[k, plus], trials[k, minus]
        assert a["project"] == b["project"] == w["project"]
        assert a["number"] == b["number"] and a["slot"] != b["slot"]
        if a["session_hash"] == b["session_hash"]:
            assert a["reuse"] == minus and int(w["abstain"]) and cents(a) == cents(b)
        writer = (int(plus in WRITTEN) - int(minus in WRITTEN)) * cents(w)
        delta = cents(a) - cents(b) + writer
        yield dict(
            panel=panel,
            plus=plus,
            minus=minus,
            project=w["project"],
            id=k,
            number=a["number"],
            before=int(b["resolved"]),
            after=int(a["resolved"]),
            same_edit=int(bool(a["patch"]) and a["patch"] == b["patch"]),
            order="shared"
            if a["session_hash"] == b["session_hash"]
            else "plus_first"
            if int(a["slot"]) < int(b["slot"])
            else "minus_first",
            reader=(cents(a) - cents(b)) / 100,
            writer=writer / 100,
            delta=delta / 100,
            output=int(a["output"])
            - int(b["output"])
            + (int(plus in WRITTEN) - int(minus in WRITTEN)) * int(w["output"]),
            calls=int(a["calls"]) - int(b["calls"]),
        )


def groups(items):
    yield "all", items
    for p in sorted({r["project"] for r in items}):
        yield p, [r for r in items if r["project"] == p]
        yield "omit " + p, [r for r in items if r["project"] != p]
    for field, levels in (
        ("order", ["plus_first", "minus_first", "shared"]),
        ("same_edit", [0, 1]),
    ):
        for x in levels:
            if group := [r for r in items if r[field] == x]:
                yield field + " " + str(x), group
    for u in (0, 1):
        for v in (0, 1):
            if group := [r for r in items if r["before"] == u and r["after"] == v]:
                yield f"grade {u}{v}", group
    # Equal tails based on the cost change, never on grade.
    yield "trim 5 each", sorted(items, key=lambda r: (r["delta"], r["id"]))[5:-5]


def summarize(items):
    r = items[0]
    v = [i["delta"] for i in items]
    counts = Counter((i["after"] - i["before"]) for i in items)
    ci = measure(v)
    return clean(
        dict(
            panel=r["panel"],
            plus=r["plus"],
            minus=r["minus"],
            n=len(items),
            gains=counts[1],
            losses=counts[-1],
            net=counts[1] - counts[-1],
            cheaper=sum(x < 0 for x in v),
            median=median(v),
            mean=ci["mean"],
            lower=ci.get("lower"),
            upper=ci.get("upper"),
            reader=fmean(i["reader"] for i in items),
            writer=fmean(i["writer"] for i in items),
            output=fmean(i["output"] for i in items),
            calls=fmean(i["calls"] for i in items),
        )
    )


def check(panel, plus, minus, items, summary):
    assert sum(a["n"] for q, a in summary.items() if q.startswith("order ")) == 114
    assert sum(a["n"] for q, a in summary.items() if q.startswith("grade ")) == 114
    assert sum(a["n"] for q, a in summary.items() if q.startswith("same_edit ")) == 114
    projects = {i["project"] for i in items}
    assert len(projects) == 8
    pooled = summary["all"]
    assert abs(pooled["mean"] - pooled["reader"] - pooled["writer"]) < 1e-6
    for p in projects:
        a, b = summary[p], summary["omit " + p]
        assert a["n"] + b["n"] == 114 and a["net"] + b["net"] == pooled["net"]
        assert abs(a["n"] * a["mean"] + b["n"] * b["mean"] - 114 * pooled["mean"]) < 1e-5
    if panel == "tickets":
        old = load("ticket-results")["comparisons"][plus + "_" + minus]["cost"]["reference"][
            "all_in"
        ]
    else:
        old = load("retention")["calendar"]["all"]["differences"][plus + "-" + minus]["costs"][
            "reference"
        ]
    for field in ("mean", "lower", "upper"):
        assert abs(old[field] - pooled[field]) < 1e-6
    return fmean(summary[p]["mean"] for p in sorted(projects))


def main(write):
    raw = []
    report = []
    for panel, pairs in PAIRS.items():
        for plus, minus in pairs:
            items = list(match(panel, plus, minus))
            stats = {k: summarize(v) for k, v in groups(items)}
            equal = check(panel, plus, minus, items, stats)
            raw.extend(items)
            report.extend(dict(group=k, **r) for k, r in stats.items())
            print(
                panel,
                plus,
                minus,
                *[round(stats["all"][k]) for k in ("mean", "median", "cheaper")],
                round(equal),
                round(stats["omit sympy/sympy"]["mean"]),
                round(stats["trim 5 each"]["mean"]),
            )
    emit_table("repair-effort", raw, write)
    emit_table("repair-concentration", report, write)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
