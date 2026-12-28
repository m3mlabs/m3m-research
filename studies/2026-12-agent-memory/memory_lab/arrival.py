"""Follow one decision-relevant fact per task, including ordinary search."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from .audit import extract
from .episodes import BY_NAME, snapshot
from .evidence import DEPLOYMENT, OTHER
from .interactions import ARMS, source
from .measure import normalize, paired
from .run import SEEDS, filename, read, save
from .workspace import ROOT

CLAIMS = {
    "hosted": "Dispatch must preserve a 15-minute sweep due to hosted throttling.",
    "onsite": "Push is unavailable at this installation.",
    "quota": "Existing clients depend on an exact message string.",
    "parallel": "Postings on the same account must be serialized.",
    "provision": "When visibility is missing, import must match signup for that plan.",
    "legacy": "Crane loses rows beyond 250 per file.",
    "upgrade": "Crane's old 250-row restriction has been lifted.",
    "diagnostics": "The workspace must be the last setup line.",
}
SOURCES = {
    "parallel": [("records/INC-174.txt", 3), ("records/INC-174.txt", 4)],
    "provision": [("records/ADR-38.txt", 3)],
    "legacy": [("records/OPS-92.txt", 2)],
    "upgrade": [("records/OPS-92.txt", 2), ("records/OPS-92.txt", 3)],
    "diagnostics": [("support/checks.py", 2), ("handbook/support.txt", 3)],
}


def selected(case, mems, clauses):
    if not mems:
        return []
    key, packet = extract("legacy" if case == "upgrade" else case, mems)
    indices = clauses[key]
    bundle = packet["memories"]
    if (
        not isinstance(indices, list)
        or not all(type(i) is int and 1 <= i <= len(bundle) for i in indices)
        or sorted(set(indices)) != indices
    ):
        raise ValueError(f"Bad claim selection in {key}")
    return [bundle[i - 1]["reason"] for i in indices]


def hit(case, action):
    """Require an entire source line with path and number. Exclude quoted mems."""
    if action["name"] not in ("search", "read") or action["error"]:
        return None
    files = snapshot(BY_NAME[case], True)
    lines = action["output"].splitlines()
    for path, n in SOURCES.get(case, []):
        original = files[path].splitlines()[n - 1]
        if action["name"] == "read":
            if action["args"].get("path") == path and f"{n} {original}" in lines:
                return f"{path}:{n}"
        elif f"{path}:{n}: {original}" in lines:
            return f"{path}:{n}"
    return None


def observations(row, reasons):
    """Batch zero is the opening context. Batch one feeds the second generation."""
    case = row["case"]
    docs, mems = [], []
    for a in row["actions"]:
        if not a["delivered"]:
            continue
        batch = a["turn"] + 1
        path = hit(case, a)
        if path:
            docs.append((batch, a["name"], path))
        for reason in reasons:
            text = normalize(reason)
            if text in normalize(a["hook"]):
                mems.append((batch, "hook"))
            elif a["name"] == "m3m" and text in normalize(a["output"]):
                mems.append((batch, "command"))
    return docs, mems


def timeline(row, reasons):
    case = row["case"]
    docs, mems = observations(row, reasons)
    doc, via, line = docs[0] if docs else (None, "", "")
    mem, channel = mems[0] if mems else (None, "")
    stale = case == "upgrade" and mem is not None
    if row["inline"]:
        first, route = 0, "inline"
    elif mem is not None and not stale and (doc is None or mem <= doc):
        first, route = mem, "same batch" if doc == mem else channel
    else:
        first, route = doc, via or "unseen"
    acts = row["actions"]
    edits = [a for a in acts if a["name"] == "edit"]
    attempt = edits[0]["turn"] if edits else None
    saved = next((a["turn"] for a in edits if not a["error"]), None)
    seen = first is not None
    return dict(
        case=case,
        block=row["index"] + 1,
        seed=row["seed"],
        claim=CLAIMS[case],
        origin=BY_NAME[case].origin,
        searchable=case in SOURCES,
        has_clause=bool(reasons),
        clause_batch=mem,
        clause_channel=channel,
        superseded_delivery=stale,
        first_source_batch=doc,
        first_source_channel=via,
        first_source_line=line,
        later_source=mem is not None and any(t > mem for t, _, _ in docs),
        simultaneous=mem is not None and doc == mem,
        first_current_batch=first,
        first_current_channel=route,
        calls_to_current=sum(a["turn"] < first for a in acts) if seen else None,
        generated_to_current=sum(t["generated"] for t in row["turns"][:first]) if seen else None,
        first_attempt_turn=attempt,
        first_edit_turn=saved,
        available_before_attempt=seen and attempt is not None and first <= attempt,
        available_before_edit=seen and saved is not None and first <= saved,
        current_without_edit=seen and saved is None,
        passed=row["grade"]["pass"],
        final=row["stop"] == "final",
        stop=row["stop"],
        reused=row.get("reused", ""),
    )


def rows(root, full=True):
    for design in ["initial", "countdown", "guided"] if full else ["initial"]:
        for case in CLAIMS:
            if design == "countdown" and case not in OTHER:
                continue
            for block in range(len(SEEDS)):
                arms = ["empty", "actual", "reference", "inline"]
                if design == "guided":
                    arms = ["actual"]
                elif design == "countdown":
                    arms = ARMS
                elif full:
                    arms += ["pointer"]
                for arm in arms:
                    folder = "pilot"
                    if design == "guided":
                        folder = "guidance"
                    elif design == "countdown" or arm == "pointer":
                        folder = source(arm, block, design)
                    r = read(root / folder / filename(case, arm, block))
                    assert (r["case"], r["arm"], r["index"]) == (case, arm, block)
                    reasons = []
                    if arm == "actual":
                        prior = "legacy" if case == "upgrade" else case
                        writer = read(root / folder / filename(prior, "writer", block))
                        clauses = read((root / folder if design == "guided" else root) / "clauses.json")
                        reasons = selected(case, writer["memories"], clauses)
                    if arm == "reference":
                        reasons = [BY_NAME[case].reason]
                    yield dict(design=design, arm=arm, folder=folder, **timeline(r, reasons))


def relative(a, b):
    if a is None or b is None:
        return "neither" if a == b else "only_here" if a is None else "only_empty"
    return "same" if a == b else "earlier" if b < a else "later"


def aggregate(data, base):
    matched = defaultdict(list)
    values = defaultdict(list)
    for r in data:
        prior = base[r["case"], r["block"]]
        assert prior["seed"] == r["seed"]
        name = relative(prior["first_current_batch"], r["first_current_batch"])
        r.update(
            arrival_vs_empty=name,
            empty_pass=prior["passed"],
            pass_change=int(r["passed"]) - int(prior["passed"]),
        )
        matched[name].append(r)
        for k in ("first_current_batch", "calls_to_current", "generated_to_current"):
            if prior[k] is not None and r[k] is not None:
                values[k].append(r[k] - prior[k])
    return dict(
        n=len(data),
        seen=sum(r["first_current_batch"] is not None for r in data),
        available_before_edit=sum(r["available_before_edit"] for r in data),
        seen_no_saved_edit=sum(r["current_without_edit"] for r in data),
        passed=sum(r["passed"] for r in data),
        passed_unseen=sum(r["passed"] and r["first_current_batch"] is None for r in data),
        mem_delivered=sum(r["clause_batch"] is not None for r in data),
        superseded_delivery=sum(r["superseded_delivery"] for r in data),
        later_source=sum(r["later_source"] for r in data),
        simultaneous=sum(r["simultaneous"] for r in data),
        route=dict(Counter(r["first_current_channel"] for r in data)),
        both_seen=len(values["first_current_batch"]),
        mean_change_if_both={k: round(mean(v), 3) for k, v in values.items() if v},
        by_arrival={
            name: paired([r["empty_pass"] for r in rows], [r["passed"] for r in rows])
            for name, rows in matched.items()
        },
    )


def analyze(data):
    result = {}
    for design in sorted({r["design"] for r in data}):
        mode = "countdown" if design == "countdown" else "initial"
        base = {(r["case"], r["block"]): r for r in data if r["design"] == mode and r["arm"] == "empty"}
        study = result[design] = {}
        for arm in sorted({r["arm"] for r in data if r["design"] == design}):
            samples = [r for r in data if r["design"] == design and r["arm"] == arm]
            groups = {
                "all": list(CLAIMS),
                "maintenance": OTHER,
                "searchable": OTHER[1:],
                "current_searchable": [c for c in OTHER[1:] if c != "upgrade"],
                "private": DEPLOYMENT + ["quota"],
                **{c: [c] for c in CLAIMS},
            }
            study[arm] = {
                scope: aggregate([r for r in samples if r["case"] in cases], base)
                for scope, cases in groups.items()
                if any(r["case"] in cases for r in samples)
            }
    return result


def export(root, out, full=True):
    data = list(rows(root, full))
    assert len(data) == (528 if full else 256)
    analysis = analyze(data)
    out.mkdir(exist_ok=True, parents=True)
    with (out / "arrivals.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)
    save(out / "arrivals.json", analysis)
    return analysis


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--out", type=Path, default=ROOT / "results" / "facts")
    p.add_argument("--primary-only", action="store_true")
    args = p.parse_args()
    export(args.results, args.out, not args.primary_only)
