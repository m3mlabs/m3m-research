"""Schedule historical replay and score complete, independently graded rollouts."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

from .availability import read_changes
from .dataset import index, sheet
from .session import materialize
from .sources import HERE, RAW
from .stream import summarize


def assemble(tasks, events, changes):
    summarize(events)
    controls = index(
        r for r in tasks if r["in_queue"] == "1" and r["reviewable"] == "1" and r["twice"] == "1"
    )
    sources = {
        e["slot"]: e
        for e in events
        if e["role"] == "writer" and e["id"] in controls and e["tree"] == "checked"
    }
    readers = [e for e in events if e["role"] == "reader" and e["id"] in controls]
    index(readers, controls)
    index(sources.values(), controls)
    if not controls:
        raise ValueError("No jobs to score")
    previous = defaultdict(list)
    jobs = []
    for e in sorted(readers, key=lambda r: (r["project"], r["at"], r["id"])):
        key = e["id"]
        t = controls[key]
        if (
            e["tree"] != "checked"
            or e["commit"] != t["opening_base"]
            or e["at"] != t["opened"]
            or e["slot"] != t["reader_slot"]
            or e["documents"] != t["document_hash"]
            or e["archive"] != int(t["worklog"])
            or t["opening_control"] != "reproduced"
            or t["repeat_control"] != "reproduced"
            or t["writer_slot"] not in sources
            or sources[t["writer_slot"]]["id"] != key
            or sources[t["writer_slot"]]["commit"] != t["landing"]
            or sources[t["writer_slot"]]["project"] != e["project"]
            or sources[t["writer_slot"]]["at"] != t["integrated"]
            or t["integrated"] <= t["opened"]
        ):
            raise ValueError("Invalid assignment or grade")
        seen = previous[e["project"]]
        allowed = [sources[slot]["id"] for slot in e["prior"] if slot in sources]
        delta = changes.get(key)
        if delta:
            added = delta["additional"].split("|") if delta["additional"] else []
            if (
                delta["checkout"] != e["commit"]
                or delta["opened"] != e["at"]
                or delta["previous_hash"] != e["documents"]
                or int(delta["prior_documents"]) != e["archive"] + len(added)
            ):
                raise ValueError("Invalid assignment clock")
            for other in added:
                if other in controls:
                    if (
                        controls[other]["integrated"] >= t["opened"]
                        or controls[other]["landing"] != t["opening_base"]
                    ):
                        raise ValueError("Recheck newly eligible writer against this checkout")
                    allowed.append(other)
        if not set(allowed) <= set(seen) or len(set(allowed)) != len(allowed):
            raise ValueError("Invalid dependency")
        jobs.append(
            dict(
                project=t["project"],
                step=len(seen) + 1,
                id=key,
                issue=t["issue"],
                opened=t["opened"],
                integrated=t["integrated"],
                checkout=t["opening_base"],
                allowed_earlier_jobs="|".join(allowed),
                prior_documents=delta["prior_documents"] if delta else t["worklog"],
                documents=delta["documents"] if delta else e["documents"],
            )
        )
        seen.append(key)
    return jobs


def score(jobs, outcomes):
    """One vote per job within a project. Equal weight per project. All jobs must be accounted for."""
    if (
        not jobs
        or not isinstance(outcomes, dict)
        or len({r["id"] for r in jobs}) != len(jobs)
        or {r["id"] for r in jobs} != set(outcomes)
    ):
        raise ValueError("Supply exactly one outcome per job")
    groups = defaultdict(list)
    for job in jobs:
        passed = outcomes[job["id"]]
        if type(passed) is not bool:
            raise ValueError("Expected a Boolean grade. Resolve infrastructure failures separately.")
        groups[job["project"]].append(passed)
    return dict(
        overall=mean(mean(g) for g in groups.values()),
        projects={project: dict(tasks=len(g), passed=sum(g)) for project, g in groups.items()},
    )


def compare(jobs, arms):
    """Compare persistence within both checkpoints, then difference the two gains."""
    if not isinstance(arms, dict) or set(arms) != {
        "base_reset",
        "base_persist",
        "trained_reset",
        "trained_persist",
    }:
        raise ValueError("Expected matched persistent and reset grades at both checkpoints")
    results = {k: score(jobs, v) for k, v in arms.items()}
    changes = {}
    for checkpoint in ("base", "trained"):
        keep = checkpoint + "_persist"
        clear = checkpoint + "_reset"
        delta = {k: int(v) - int(arms[clear][k]) for k, v in arms[keep].items()}
        changes[checkpoint] = dict(
            gain=results[keep]["overall"] - results[clear]["overall"],
            wins=sum(x > 0 for x in delta.values()),
            losses=sum(x < 0 for x in delta.values()),
        )
    return dict(
        arms=results,
        persistence=changes,
        change_in_persistence_gain=changes["trained"]["gain"] - changes["base"]["gain"],
    )


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("Duplicate grade or arm")
    return obj


def build(folder, verify):
    with (folder / "replay.csv").open() as f:
        tasks = list(csv.DictReader(f))
    events = list(map(json.loads, (folder / "replay-stream.jsonl").read_text().splitlines()))
    jobs = assemble(tasks, events, read_changes(folder))
    path = folder / "replay-episodes.csv"
    if verify:
        if path.read_bytes() != sheet(jobs).encode():
            raise ValueError("Episode plan changed")
    else:
        path.write_text(sheet(jobs))
    return jobs


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify", action="store_true")
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--export",
        nargs=2,
        metavar=("JOB", "DIR"),
        help="Export a scheduled assignment and its private grading controls to a fresh directory",
    )
    p.add_argument("--raw", type=Path, default=RAW)
    g.add_argument(
        "--score", type=argparse.FileType("r"), help="JSON mapping from all job IDs to Boolean outcomes"
    )
    g.add_argument(
        "--compare",
        type=argparse.FileType("r"),
        help="JSON object with a grade mapping for base_reset, base_persist, trained_reset and trained_persist",
    )
    args = p.parse_args()
    grades = args.score or args.compare
    plan = build(HERE.parent / "results", args.verify or bool(grades) or bool(args.export))
    print(len(plan), "jobs in", len({e["project"] for e in plan}), "projects", file=sys.stderr)
    if args.export:
        key, dest = args.export
        job = index(plan).get(key)
        if job is None:
            p.error("Select one of the jobs in replay-episodes.csv")
        print(json.dumps(materialize(args.raw, key, Path(dest), assignment=job), indent=2))
    elif grades:
        with grades:
            evaluate = compare if args.compare else score
            print(json.dumps(evaluate(plan, json.load(grades, object_pairs_hook=unique)), indent=2))
