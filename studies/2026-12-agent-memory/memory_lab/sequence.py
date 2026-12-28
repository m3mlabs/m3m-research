"""Distinguish automatic and explicit recall, source visits, and later action."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path
from statistics import mean

from .arrival import observations, rows
from .episodes import BY_NAME
from .evidence import OTHER
from .measure import cell, m3m_action, normalize
from .replicate import POINTER
from .run import filename, read, save
from .workspace import ROOT


def inherited(folder, case, arm, index):
    if arm == "pointer":
        return [POINTER]
    if arm == "reference":
        return [BY_NAME[case].reason]
    if arm == "actual":
        writer = read(folder / filename("legacy" if case == "upgrade" else case, "writer", index))
        return [m["reason"] for m in writer["memories"]]
    return []


def sequence(row, reasons):
    """Use whole batches. Different mems can be delivered on different channels."""
    docs, mems = observations(row, reasons)
    first = min((b for b, _ in mems), default=None)
    channels = {k for b, k in mems if b == first}
    route = "+".join(sorted(channels)) if channels else "none"
    actions = row["actions"]
    saved = [a["turn"] for a in actions if a["name"] == "edit" and not a["error"]]
    edit = saved[0] if saved else None
    attempted = any(a["name"] == "edit" for a in actions)
    lookups = [a for a in actions if m3m_action(a)[0] in ("lookup", "show")]
    ok = [a for a in lookups if m3m_action(a)[1]]
    # A second request can be for an ID, revision or a different record.
    # Require the same complete text, first on a hook and later in the output.
    repeats = [
        a
        for a in ok
        if a["delivered"]
        and (edit is None or a["turn"] < edit)
        and any(
            normalize(r) in normalize(a["output"])
            and any(
                b["delivered"] and b["turn"] < a["turn"] and normalize(r) in normalize(b["hook"])
                for b in actions
            )
            for r in reasons
        )
    ]
    before = [b for b, _, _ in docs if edit is not None and b <= edit]
    revisit = any(first is not None and first < b for b in before)
    passed = row["grade"]["pass"]
    if passed:
        outcome = "passed"
    elif saved:
        outcome = "failed_patch"
    elif attempted:
        outcome = "rejected_edit"
    else:
        outcome = "no_edit_attempt"
    return dict(
        inherited=bool(reasons),
        first_delivery=route,
        lookup_requested=bool(lookups),
        lookup_accepted=bool(ok),
        repeated_text_before_edit=bool(repeats),
        source_seen=bool(docs),
        source_before_edit=bool(before),
        inherited_then_source_then_edit=revisit,
        inherited_then_source_then_pass=revisit and passed,
        outcome=outcome,
        submitted=passed and row["stop"] == "final",
    )


def panel(results, full=True):
    data = []
    for item in rows(results, full):
        folder = results / item["folder"]
        case, arm, index = item["case"], item["arm"], item["block"] - 1
        r = read(folder / filename(case, arm, index))
        s = sequence(r, inherited(folder, case, arm, index))
        assert s["source_seen"] == (item["first_source_batch"] is not None)
        assert item["passed"] == (s["outcome"] == "passed")
        keys = ("case", "block", "seed", "design", "arm", "reused", "stop", "passed")
        data.append({**{k: item[k] for k in keys}, **s})
    return data


def summary(group):
    keys = (
        "inherited",
        "lookup_requested",
        "lookup_accepted",
        "repeated_text_before_edit",
        "source_seen",
        "source_before_edit",
        "inherited_then_source_then_edit",
        "inherited_then_source_then_pass",
        "submitted",
    )
    result = {k: sum(t[k] for t in group) for k in keys}
    for key in ("first_delivery", "outcome"):
        result[key] = dict(Counter(t[key] for t in group))
    result["stops_without_saved_edit"] = dict(
        Counter(t["stop"] for t in group if t["outcome"] in ("no_edit_attempt", "rejected_edit"))
    )
    for metric in ("passed", "submitted"):
        cells = [
            cell([t[metric] for t in group if t["case"] == case])
            for case in sorted({t["case"] for t in group})
        ]
        result[metric + "_variation"] = dict(
            **Counter(c["category"] for c in cells),
            mixed4=round(mean(c["mixed4"] for c in cells), 4),
        )
    return dict(n=len(group), **result)


def transitions(left, right):
    """Count wins and losses by what happened to the unsuccessful sibling."""
    a = {(t["case"], t["block"]): t for t in left}
    b = {(t["case"], t["block"]): t for t in right}
    assert a.keys() == b.keys() and len(a) == len(left) == len(right)
    assert all(a[k]["seed"] == b[k]["seed"] for k in a)

    def changes(x, y):
        missed = [t for k, t in x.items() if not t["passed"] and y[k]["passed"]]
        return dict(
            n=len(missed),
            unsuccessful=dict(Counter(r["outcome"] for r in missed)),
            both_saw_source=sum(
                x[k]["source_seen"] and y[k]["source_seen"]
                for k in x
                if not x[k]["passed"] and y[k]["passed"]
            ),
        )

    return dict(gains=changes(a, b), losses=changes(b, a))


def analyze(data):
    results = {}
    for name, cases in [("maintenance", OTHER), ("searchable", OTHER[1:])]:
        groups = {}
        for r in data:
            if r["case"] in cases:
                groups.setdefault(r["design"] + "-" + r["arm"], []).append(r)
        results[name] = dict(
            arms={k: summary(g) for k, g in groups.items()},
            pairs={
                b + " vs " + a: transitions(groups[a], group)
                for b, group in groups.items()
                for a in (
                    ["countdown-empty", "countdown-reference"]
                    if b.startswith("countdown-")
                    else ["initial-empty", "initial-reference"]
                )
                if b != a and not b.endswith("-empty")
            },
        )
    return results


def export(root, out, full=True):
    data = panel(root, full)
    out.mkdir(exist_ok=True, parents=True)
    with (out / "sequences.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)
    save(out / "sequences.json", analyze(data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--primary-only", action="store_true")
    args = p.parse_args()
    export(args.results, args.results / "facts", not args.primary_only)
