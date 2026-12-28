"""Change a writer instruction once and follow its actual records into the original reader."""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter
from pathlib import Path
from statistics import mean

from . import audit
from .backend import LocalQwen, verify
from .episodes import CASES, snapshot
from .evidence import DEPLOYMENT, OTHER, contrast, costs, features, flatten, mean_cost
from .grade import grade
from .measure import cell, paired, reader_metrics, summarize, writer_metrics
from .run import SEEDS, digest, filename, read, record, save, scenario_seed
from .workspace import ROOT

GUIDE = (
    "Before finishing this review, consider the next engineer. If a change depends on a "
    "non-obvious constraint, use m3m link to connect the precise implementation lines and "
    "all local evidence that could invalidate it. State what could break, why and what to "
    "recheck. Attribute facts available only in the request to the requester. Skip a link for "
    "obvious behavior, speculation or information already recorded. Do not save a review summary."
)
WRITERS = [ep for ep in CASES if not ep.revised]


class Guide:
    def __init__(self, model):
        self.model = model

    def session(self):
        return self.model.session()

    def complete(self, state, messages, tools, seed, limit):
        if any(t["function"]["name"] == "edit" for t in tools):
            raise ValueError("Guidance belongs only in the writer")
        if len(messages) == 2:
            messages[0]["content"] += "\n\n" + GUIDE
        return self.model.complete(state, messages, tools, seed, limit)


def from_pilot(pilot, ep, index):
    name = filename(ep.name, "empty", index)
    return dict(read(pilot / name), arm="actual", reused="pilot/" + name)


def manifest(root, model, binary):
    old = read(root / "pilot" / "manifest.json")
    assert old["checkpoint"] == verify(model) and old["binary"] == digest([binary])
    files = [
        ROOT / "memory_lab" / f"{name}.py"
        for name in ("run", "agent", "backend", "episodes", "workspace", "grade", "policies")
    ]
    assert old["harness"] == digest(files + list((ROOT / "templates").glob("*.txt")))
    return dict(original=old, guide=GUIDE, intervention=digest([Path(__file__)]))


def sample(args):
    out = args.results / "guidance"
    out.mkdir(exist_ok=True)
    conf = manifest(args.results, args.model, args.binary)
    path = out / "manifest.json"
    if path.exists() and read(path) != conf:
        raise ValueError("Guidance configuration changed")
    save(path, conf)
    model = LocalQwen(args.model, conf["original"]["effort"])
    guide = Guide(model)
    for i, seed in enumerate(SEEDS):
        rng = random.Random(seed)
        order = list(WRITERS)
        rng.shuffle(order)
        for ep in order:
            record(out, guide, args.binary, ep, "writer", i)
    audit.export(writers(out), out)
    print("Ready for masked review", flush=True)
    for i, seed in enumerate(SEEDS):
        order = list(CASES)
        random.Random(seed).shuffle(order)
        for ep in order:
            path = out / filename(ep.name, "actual", i)
            if path.exists():
                continue
            earlier = "legacy" if ep.revised else ep.name
            mems = read(out / filename(earlier, "writer", i))["memories"]
            if mems:
                record(out, model, args.binary, ep, "actual", i, mems)
            else:
                save(path, from_pilot(args.results / "pilot", ep, i))


def checked(out, ep, arm, index):
    row = read(out / filename(ep.name, arm, index))
    assert (row["case"], row["arm"], row["index"]) == (ep.name, arm, index)
    assert row["seed"] == scenario_seed(index, ep, "writer" if arm == "writer" else "reader")
    return row


def writers(out):
    rows = {}
    for ep in WRITERS:
        openings = set()
        for i in range(len(SEEDS)):
            r = checked(out, ep, "writer", i)
            assert "reused" not in r
            r["metrics"] = writer_metrics(ep, r)
            openings.add(r["turns"][0]["input_hash"])
            rows[ep.name, "writer", i] = r
        assert len(openings) == 1
    return rows


def load(root, labels):
    out = root / "guidance"
    manifest = read(out / "manifest.json")
    assert manifest["guide"] == GUIDE
    pilot = root / "pilot"
    assert read(pilot / "manifest.json") == manifest["original"]
    cap = manifest["original"]["full_prefill_cap"]
    _, original = summarize(pilot, len(SEEDS))
    audit.attach(original, read(pilot / "labels.json"))
    guided = writers(out)
    audit.attach(guided, labels)
    for ep in CASES:
        for i in range(len(SEEDS)):
            key = ("legacy" if ep.revised else ep.name, "writer", i)
            w = guided[key]
            assert w["initial_head"] == original[key]["initial_head"]
            assert w["turns"][0]["input_hash"] != original[key]["turns"][0]["input_hash"]
            empty = original[ep.name, "empty", i]
            r = checked(out, ep, "actual", i)
            assert r["initial_head"] == empty["initial_head"]
            assert grade(ep, {**snapshot(ep, True), **r["edits"]}) == r["grade"]
            if not w["memories"]:
                assert r == from_pilot(pilot, ep, i)
            else:
                assert "reused" not in r
                if not r["session_start"]:
                    assert r["turns"][0]["input_hash"] == empty["turns"][0]["input_hash"]
            r["metrics"] = reader_metrics(ep, r, w)
            guided[ep.name, "actual", i] = r
    return flatten(original, cap), flatten(guided, cap)


def reviews(items):
    keys = [
        "visible",
        "attempted",
        "wrote",
        "focus",
        "coverage",
        "lines",
        "audit_true",
        "audit_grounded",
        "audit_useful",
        "audit_actionable",
        "audit_complete",
        "audit_extra",
        "final",
        "read_skill",
    ]
    per_task = {
        ep.name: cell([bool(r["audit_complete"]) for r in items if r["case"] == ep.name])
        for ep in WRITERS
        if not ep.control
    }
    return dict(
        n=len(items),
        **features(items, keys),
        cost=mean_cost(items),
        stops=dict(Counter(r["stop"] for r in items)),
        per_task=per_task,
        mixed4=round(mean(c["mixed4"] for c in per_task.values()), 4),
    )


def handoffs(items, arm, cases):
    ws = {(w["case"], w["block"]): w for w in items if w["arm"] == "writer"}
    readers = [r for r in items if r["arm"] == arm and r["case"] in cases]
    jobs = []
    for r in readers:
        w = ws["legacy" if r["case"] == "upgrade" else r["case"], r["block"]]
        jobs.append(
            dict(
                r,
                **{k: w[k] + r[k] for k in ("calls", "seconds", "output_tokens", "prefill_tokens")},
                both_final_pass=w["final"] and r["complete_pass"],
            )
        )
    return readers, dict(
        reader=costs(readers),
        with_review=costs(jobs),
        **features(
            jobs,
            [
                "initial",
                "inherited_quality",
                "delivered",
                "reason_before_edit",
                "complete_pass",
                "both_final_pass",
                "edited",
                "final",
                "drift",
            ],
        ),
        by_case={case: sum(r["passed"] for r in readers if r["case"] == case) for case in cases},
    )


def compare(original, guided):
    result = dict(writers={}, readers={})
    reviews_by_arm = []
    for arm, items in [("standard", original), ("guided", guided)]:
        rows = [r for r in items if r["arm"] == "writer"]
        substantive = sorted(
            [r for r in rows if r["case"] != "welcome"], key=lambda r: (r["case"], r["block"])
        )
        reviews_by_arm.append(substantive)
        result["writers"][arm] = reviews(substantive)
        result["writers"][arm]["control_written"] = sum(
            r["wrote"] for r in rows if r["case"] == "welcome"
        )
    result["writers"]["changes"] = {
        k: paired(*[[bool(r[k]) for r in rows] for rows in reviews_by_arm])
        for k in ["wrote", "audit_complete", "final"]
    }
    for scope, cases in [
        ("all", DEPLOYMENT + OTHER),
        ("maintenance", OTHER),
        ("searchable", OTHER[1:]),
        ("control", ["welcome"]),
    ]:
        g = result["readers"][scope] = {}
        empty, g["empty"] = handoffs(original, "empty", cases)
        standard, g["standard"] = handoffs(original, "actual", cases)
        variant, g["guided"] = handoffs(guided, "actual", cases)
        g["guided_vs_standard"] = contrast(standard, variant)
        g["guided_vs_empty"] = contrast(empty, variant)
    return result


def analyze(root, labels):
    original, guided = load(root, labels)
    out = root / "guidance"
    result = compare(original, guided)
    save(out / "comparison.json", result)
    with (out / "rollouts.csv").open("w", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for row in guided for k in row)), lineterminator="\n"
        )
        w.writeheader()
        w.writerows(guided)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--measure", action="store_true")
    p.add_argument("--labels", type=Path)
    args = p.parse_args()
    if not args.measure:
        sample(args)
    if args.labels:
        analyze(args.results, read(args.labels))
    elif args.measure:
        out = args.results / "guidance"
        audit.export(writers(out), out)


if __name__ == "__main__":
    main()
