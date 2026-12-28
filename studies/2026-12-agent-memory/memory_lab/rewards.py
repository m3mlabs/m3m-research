"""Check which potential writer rewards can discriminate among repeated reviews."""

from __future__ import annotations

import argparse
import csv
from itertools import combinations
from pathlib import Path

from . import audit, guidance
from .evidence import DEPLOYMENT, OTHER, flatten
from .measure import summarize
from .run import SEEDS, read, save
from .workspace import ROOT

SIGNALS = ("wrote", "complete", "complete_final", "passes", "pass_delta", "submitted_delta")


def reviewer(w, pairs):
    """Credit the shared export review once, including *both* later outcomes."""
    expected = [w["case"], "upgrade"] if w["case"] == "legacy" else [w["case"]]
    assert sorted(b["case"] for _, b in pairs) == expected
    for left, right in pairs:
        assert left["arm"] == "empty" and right["arm"] == "actual"
        assert left["seed"] == right["seed"] and left["case"] == right["case"]
        assert w["block"] == left["block"] == right["block"]
        assert w["wrote"] == right["initial"]
        if not w["wrote"]:
            assert right["session_copy"]
            for key in ("passed", "complete_pass"):
                assert left[key] == right[key]
    complete = bool(w["audit_complete"])
    return dict(
        case=w["case"],
        block=w["block"],
        writer_seed=w["seed"],
        futures=len(pairs),
        wrote=int(w["wrote"]),
        complete=int(complete),
        complete_final=int(complete and w["final"]),
        passes=sum(b["passed"] for a, b in pairs),
        gains=sum(b["passed"] and not a["passed"] for a, b in pairs),
        losses=sum(a["passed"] and not b["passed"] for a, b in pairs),
        pass_delta=sum(int(b["passed"]) - int(a["passed"]) for a, b in pairs),
        submitted_delta=sum(int(b["complete_pass"]) - int(a["complete_pass"]) for a, b in pairs),
    )


def collect(baseline, policy):
    empty = {(r["case"], r["block"]): r for r in baseline if r["arm"] == "empty"}
    actual = {(r["case"], r["block"]): r for r in policy if r["arm"] == "actual"}
    out = []
    for w in policy:
        c = w["case"]
        if w["arm"] != "writer" or c == "welcome":
            continue
        names = [c, "upgrade"] if c == "legacy" else [c]
        keys = [(name, w["block"]) for name in names]
        out.append(reviewer(w, [(empty[k], actual[k]) for k in keys]))
    assert sorted((r["case"], r["block"]) for r in out) == sorted(
        (k, i) for k in DEPLOYMENT + OTHER if k != "upgrade" for i in range(1, len(SEEDS) + 1)
    )
    return sorted(out, key=lambda r: (r["case"], r["block"]))


def groups(items):
    """Exact counts of varying groups, including those with losses but no gains."""
    gs = [
        g
        for case in sorted({r["case"] for r in items})
        for g in combinations([r for r in items if r["case"] == case], 4)
    ]

    def mixed(g, k):
        return len({r[k] for r in g}) > 1

    return dict(
        groups=len(gs),
        mixed={k: sum(mixed(g, k) for g in gs) for k in SIGNALS},
        raw_varies_empty_handoffs=sum(mixed(g, "passes") and not any(r["wrote"] for r in g) for g in gs),
        raw_varies_flat_delta=sum(mixed(g, "passes") and not mixed(g, "pass_delta") for g in gs),
        delta_varies_with_gain=sum(
            mixed(g, "pass_delta") and any(r["pass_delta"] > 0 for r in g) for g in gs
        ),
    )


def summary(items):
    return dict(
        n=len(items),
        **groups(items),
        positive=sum(r["pass_delta"] > 0 for r in items),
        negative=sum(r["pass_delta"] < 0 for r in items),
        split=sum(r["gains"] > 0 and r["losses"] > 0 for r in items),
        downstream_pass_without_mem=sum(r["passes"] for r in items if not r["wrote"]),
        **{
            k: sum(r[k] for r in items)
            for k in ("futures", "passes", "gains", "losses", "wrote", "complete", "complete_final")
        },
    )


def export(root, out, full=True):
    d = root / "pilot"
    if full:
        original, guided = guidance.load(root, read(root / "guidance/labels.json"))
        policies = {"standard": original, "guided": guided}
    else:
        _, data = summarize(d, len(SEEDS))
        audit.attach(data, read(d / "labels.json"))
        original = flatten(data, read(d / "manifest.json")["full_prefill_cap"])
        policies = {"standard": original}
    scores, table = {}, []
    for name, policy in policies.items():
        items = collect(original, policy)
        table.extend(dict(policy=name, **r) for r in items)
        scopes = {"all": DEPLOYMENT + OTHER, "maintenance": OTHER, "searchable": OTHER[1:]}
        scores[name] = {
            k: summary([r for r in items if r["case"] in cases]) for k, cases in scopes.items()
        }
    out.mkdir(exist_ok=True, parents=True)
    save(out / "rewards.json", scores)
    with (out / "rewards.csv").open("w", newline="") as file:
        w = csv.DictWriter(file, fieldnames=list(table[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    return scores


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--primary-only", action="store_true")
    args = p.parse_args()
    export(args.results, args.results / "facts", not args.primary_only)
