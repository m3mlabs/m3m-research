"""Cross the remaining-call cue with three inherited states on common tasks.

The first budget check covers two seed blocks. Keep those exact results and
complete the missing cells. Do not rerun earlier successes or failures.
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter
from dataclasses import replace
from pathlib import Path

from .backend import LocalQwen, verify
from .budget import BLOCKS, Countdown
from .episodes import BY_NAME, snapshot
from .evidence import OTHER, check_trace, contrast, costs
from .grade import grade
from .measure import reader_metrics
from .replicate import POINTER
from .run import SEEDS, digest, filename, read, reader_inputs, record, save, scenario_seed
from .workspace import ROOT

ARMS = ["empty", "pointer", "reference"]
MODES = ["initial", "countdown"]


def source(arm, index, mode):
    if mode == "initial":
        return "pointer" if arm == "pointer" else "pilot"
    if index in BLOCKS and arm != "pointer":
        return "countdown"
    return "interactions"


def jobs(index):
    remaining = [
        (k, arm) for k in OTHER for arm in ARMS if source(arm, index, "countdown") == "interactions"
    ]
    random.Random(SEEDS[index]).shuffle(remaining)
    return remaining


def material(case, arm):
    ep = BY_NAME[case]
    if arm == "pointer":
        return replace(ep, reason=POINTER), "reference"
    return ep, arm


def measure(row, case, index, arm, mode, cap):
    ep, kind = material(case, arm)
    assert (row["case"], row["index"], row["arm"]) == (case, index, arm)
    assert row["seed"] == scenario_seed(index, ep, "reader") and "reused" not in row
    assert grade(ep, {**snapshot(ep, True), **row["edits"]}) == row["grade"]
    check_trace(row, {}, cap)
    assert not row["inline"] and (not ep.reason or ep.reason not in row["session_start"])
    metrics = reader_metrics(ep, dict(row, arm=kind), {})
    acts = row["actions"]
    sizes = Counter(e["turn"] for e in acts)
    allowed = {ep.focus} | {p.partition(":")[0] for p in ep.anchors}
    outside = sum(
        e["name"] == "read"
        and not e["error"]
        and e["args"]["path"].endswith(".py")
        and e["args"]["path"] not in allowed
        for e in acts
    )
    return dict(
        case=case,
        block=index + 1,
        mode=mode,
        arm=arm,
        folder=source(arm, index, mode),
        seed=row["seed"],
        stop=row["stop"],
        seconds=row["seconds"],
        prefill_tokens=row["prefill_tokens"],
        output_tokens=row["output_tokens"],
        calls=len(acts),
        wide=max(sizes.values(), default=0) >= 4,
        other_code_reads=outside,
        delivered=metrics["delivered"],
        source_turn=metrics["source_turn"],
        reason_turn=metrics["reason_turn"],
        first_edit=metrics["first_edit"],
        source_after_reason=metrics["consulted_after"],
        drift=metrics["drift"],
        edited=metrics["edited"],
        passed=metrics["passed"],
        submitted=metrics["submitted"],
        final=row["stop"] == "final",
    )


def collect(results):
    cap = read(results / "pilot" / "manifest.json")["full_prefill_cap"]
    flat = []
    for i in range(len(SEEDS)):
        for case in OTHER:
            heads = set()
            for arm in ARMS:
                opening = None
                for mode in MODES:
                    path = results / source(arm, i, mode) / filename(case, arm, i)
                    row = read(path)
                    heads.add(row["initial_head"])
                    prompt = row["turns"][0]["input_hash"]
                    first = [(e["name"], e["args"]) for e in row["actions"] if e["turn"] == 0]
                    if mode == "initial":
                        opening = prompt, first
                    assert opening[0] == prompt
                    measured = measure(row, case, i, arm, mode, cap)
                    flat.append(dict(**measured, same_first_calls=opening[1] == first))
            assert len(heads) == 1
    return flat


def summarize(rows):
    stats, changes = {}, {}
    groups = {}
    for mode in MODES:
        stats[mode] = {}
        changes[mode] = {}
        for arm in ARMS:
            g = [r for r in rows if r["mode"] == mode and r["arm"] == arm]
            groups[mode, arm] = g
            stats[mode][arm] = dict(
                **costs(g),
                **{
                    k: sum(r[k] for r in g)
                    for k in (
                        "submitted",
                        "edited",
                        "final",
                        "wide",
                        "other_code_reads",
                        "delivered",
                        "source_after_reason",
                        "drift",
                        "same_first_calls",
                    )
                },
                stops=dict(Counter(r["stop"] for r in g)),
                by_case={
                    k: sum(r["passed"] for r in g if r["case"] == k)
                    for k in OTHER
                    if any(r["case"] == k for r in g)
                },
            )
        for a, b in [("empty", "pointer"), ("empty", "reference"), ("pointer", "reference")]:
            changes[mode][f"{b}_vs_{a}"] = contrast(groups[mode, a], groups[mode, b])
    changes["countdown_vs_initial"] = {
        a: contrast(groups["initial", a], groups["countdown", a]) for a in ARMS
    }
    return dict(conditions=stats, comparisons=changes)


def analyze(root):
    flat = collect(root)
    dest = root / "interactions"
    assert len(flat) == len(MODES) * len(ARMS) * len(OTHER) * len(SEEDS)
    counts = Counter(r["folder"] for r in flat)
    assert counts == dict(pilot=96, countdown=24, pointer=48, interactions=120)
    report = dict(
        reused_from=counts,
        maintenance=summarize(flat),
        searchable=summarize([r for r in flat if r["case"] != "quota"]),
        extension=summarize([r for r in flat if r["block"] - 1 not in BLOCKS]),
        initial_budget_blocks=summarize([r for r in flat if r["block"] - 1 in BLOCKS]),
    )
    save(dest / "comparison.json", report)
    with (dest / "decisions.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(flat[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(flat)
    return report


def run(root, model, binary):
    baseline = read(root / "pilot" / "manifest.json")
    assert verify(model) == baseline["checkpoint"] and digest([binary]) == baseline["binary"]
    core = [
        ROOT / "memory_lab" / (x + ".py")
        for x in ("agent", "backend", "run", "episodes", "policies", "grade", "workspace")
    ]
    assert baseline["harness"] == digest(core + list((ROOT / "templates").glob("*.txt")))
    inputs = {s: read(root / s / "manifest.json") for s in ("pointer", "countdown")}
    assert all(s["original"] == baseline for s in inputs.values())
    assert inputs["countdown"]["intervention"] == digest([ROOT / "memory_lab/budget.py"])
    assert inputs["pointer"]["harness"] == digest(
        [ROOT / "memory_lab" / (s + ".py") for s in ("replicate", "probe", "budget")]
    )
    files = [
        ROOT / "memory_lab" / (s + ".py")
        for s in ("interactions", "evidence", "budget", "replicate", "measure")
    ]
    config = dict(inputs=inputs, harness=digest(files), tasks=OTHER)
    dest = root / "interactions"
    dest.mkdir(exist_ok=True)
    path = dest / "manifest.json"
    if path.exists() and read(path) != config:
        raise ValueError("Mismatched interaction study")
    save(path, config)
    runner = Countdown(LocalQwen(model, baseline["effort"]))
    for i in range(len(SEEDS)):
        for case, arm in jobs(i):
            ep, kind = material(case, arm)
            records, inline = reader_inputs(ep, kind, {})
            record(dest, runner, binary, ep, arm, i, records, inline)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--measure", action="store_true")
    args = p.parse_args()
    if not args.measure:
        run(args.results, args.model, args.binary)
    report = analyze(args.results)
    print("Checked", report["reused_from"])


if __name__ == "__main__":
    main()
