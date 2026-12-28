"""Retest branch losses twice with all published selectors and old checks in the same checkout."""

import argparse
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git

from .catalog import encode
from .consequences import inventory
from .exercise import check_envs, execute, inputs
from .fresh import MODULES, runtime_id
from .sources import RAW, datasets, repositories


def signature(probe):
    return probe["reader"], probe["path"], probe["mode"], probe["first"], probe["last"]


def scheduled(probes, candidates):
    """Only replay edits regenerated from the pinned code, never commands or edits from receipts."""
    table = {}
    for p in probes:
        key = signature(p)
        if key in table or not set(p["lost"]) <= set(p["tests"]):
            raise ValueError("Invalid probe")
        table[key] = p
    hits = defaultdict(list)
    for k, edit, tests in candidates:
        key = k, edit.path, edit.mode, edit.first, edit.first + len(edit.new) - 1
        p = table.pop(key, None)
        if (
            not p
            or p["tests"] != sorted(tests)
            or bool(p["lost"]) != (p["state"] == "earlier_regression")
        ):
            raise ValueError("Probe inventory mismatch")
        if p["lost"]:
            hits[k].append((p, edit))
    if table:
        raise ValueError("Unknown probe")
    return hits


def outcome(res, labels):
    if res.get("exit") not in (0, 1) or set(res["status"]) != labels:
        return None
    if not set(res["status"].values()) <= {"failed", "passed"}:
        return None
    failed = {s for s in labels if res["status"][s] == "failed"}
    return failed if bool(res["exit"]) == bool(failed) else None


def confirm(targets, labels, before, fixed, broken, lost):
    """The published patch must fix every new check while preserving all older ones."""
    if len(before) != 2 or len(fixed) != 2 or len(broken) != 2 or not targets or not lost:
        raise ValueError("Need two complete runs")
    if not targets.isdisjoint(lost) or not (targets | lost) <= labels:
        raise ValueError("Not disjoint or not tested")
    if any(outcome(r, labels) != targets for r in before) or any(
        outcome(r, labels) != set() for r in fixed
    ):
        return "bad_control", []
    failures = [outcome(r, labels) for r in broken]
    if any(f is None for f in failures):
        return "unresolved", []
    if failures[0] != failures[1]:
        return "unstable", []
    failed = failures[0]
    if failed & targets or not lost <= failed:
        return "not_replicated", []
    return "replicated", sorted(failed)


def run(raw, envs, traces, probes, out, workers):
    check_envs(envs)
    datasets(raw)
    jobs, tasks, history = inputs(raw)
    repos = {n: path for n, path, _ in repositories(raw)}
    selected = scheduled(
        map(json.loads, probes.read_text().splitlines()),
        inventory(jobs, tasks, history, traces, repos, True),
    )

    def check(k):
        t = history[k]
        data = tasks[k]
        targets = set(data["FAIL_TO_PASS"])
        keep = set(data["PASS_TO_PASS"])
        past = {s for p, _ in selected[k] for s in p["lost"]}
        labels = targets | keep | past
        archive = git(repos[t["repo"]], "archive", "--format=tar", jobs[k]["checkout"])
        venv = envs / ("fresh" + runtime_id(t))

        def twice(fix, edit=None):
            patches = [data["test_patch"]] + ([data["patch"]] if fix else [])
            return [
                execute(venv, archive, MODULES[t["repo"]], [], labels, patches, edit, trace=False)
                for _ in range(2)
            ]

        before = twice(False)
        fixed = twice(True)
        result = []
        for p, edit in selected[k]:
            broken = twice(True, edit.omit)
            state, failed = confirm(targets, labels, before, fixed, broken, set(p["lost"]))
            trial = {f: p[f] for f in ("reader", "first", "last", "path", "mode", "lost")}
            result.append(dict(**trial, state=state, failed=failed, broken=broken))
            print(k, edit.first, state, len(failed), len(keep.intersection(failed)), flush=True)
        return dict(id=k, before=before, fixed=fixed, variants=result)

    with out.open("x") as f, ThreadPoolExecutor(max_workers=workers) as pool:
        for entry in pool.map(check, selected):
            print(encode(entry), file=f, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--envs", required=True, type=Path)
    p.add_argument("--traces", required=True, type=Path)
    p.add_argument("--probes", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    run(a.raw.resolve(), a.envs.resolve(), a.traces, a.probes, a.out, a.workers)
