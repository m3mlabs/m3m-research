"""Replay omissions from actual fixes against the new request and earlier regression tests."""

import argparse
import ast
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from field_lab.history import git

from .catalog import encode
from .exercise import check_envs, execute, inputs, predecessors
from .fresh import MODULES, runtime_id
from .links import source_path
from .sources import RAW, datasets, repositories


@dataclass(frozen=True)
class Edit:
    path: str
    first: int
    old: tuple
    new: tuple
    mode: str = "block"

    def locations(self):
        return {(self.path, self.first + i) for i in range(len(self.new))}

    def omit(self, root):
        file = root / self.path
        if not file.resolve().is_relative_to(root.resolve()) or file.is_symlink():
            raise ValueError("Unknown source")
        lines = file.read_text().splitlines(keepends=True)
        begin = self.first - 1
        if not self.new or begin < 0 or tuple(lines[begin : begin + len(self.new)]) != self.new:
            raise ValueError("Patch changed")
        lines[begin : begin + len(self.new)] = self.old
        file.write_text("".join(lines))


def edits(patch):
    """Each uninterrupted block of +/- lines in one hunk, restricted to source additions or replacements."""
    result = []
    path = None
    pos = None
    old, new = [], []
    for line in [*patch.splitlines(keepends=True), ""]:
        if pos is not None and line.startswith(("+", "-")):
            if line.startswith("+"):
                new.append(line[1:])
                pos += 1
            else:
                old.append(line[1:])
            continue
        if new and path and source_path(path):
            result.append(Edit(path, pos - len(new), tuple(old), tuple(new)))
        old, new = [], []
        if line.startswith("diff --git "):
            path = pos = None
        elif line.startswith("+++ b/"):
            path = line[6:].strip()
        elif line.startswith("@@ "):
            m = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if not m:
                raise ValueError("Unexpected diff")
            pos = int(m[1])
        elif pos is not None and line.startswith(" "):
            pos += 1
    return result


def passed_both(rec, tests):
    return {
        test
        for test in tests
        if all(rec["earlier_" + stage]["status"].get(test) == "passed" for stage in ("before", "after"))
    }


def reproducible(rec, targets):
    return (
        bool(targets)
        and rec["current_before"].get("exit") == 1
        and rec["current_after"].get("exit") == 0
        and all(
            rec["current_before"]["status"].get(s) == "failed"
            and rec["current_after"]["status"].get(s) == "passed"
            for s in targets
        )
    )


def hit(rec, role, test):
    return {tuple(x) for x in rec[role + "_after"]["lines"].get(test, [])}


def branch_edits(path, source, available, touched):
    """Skip a branch exercised by a past check and absent from the new request's trace."""
    lines = source.splitlines(keepends=True)
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.If):
            continue
        for arm, body in (("skip_if", node.body), ("skip_else", node.orelse)):
            if not body:
                continue
            start, end = body[0].lineno, body[-1].end_lineno
            scope = {(path, i) for i in range(start, end + 1)}
            if not available & scope or touched & scope:
                continue
            if arm == "skip_if":
                # Disable the conditional so any following elif / else still runs.
                t = node.test
                first, last = t.lineno, t.end_lineno
                prefix = lines[first - 1].encode()[: t.col_offset].decode()
                suffix = lines[last - 1].encode()[t.end_col_offset :].decode()
                replacement = prefix + "False" + suffix
            else:
                # Only remove an actual final else suite, never an elif chain.
                if lines[start - 1].lstrip().startswith("elif ") or body[0].col_offset <= node.col_offset:
                    continue
                first, last = start, end
                prefix = lines[first - 1][: body[0].col_offset]
                if prefix.strip():
                    continue
                replacement = prefix + "pass\n"
            original = tuple(lines[first - 1 : last])
            yield Edit(path, first, (replacement,), original, arm), scope


def branches(candidates, job, tasks, rec, repo, revision):
    touched = set().union(*(hit(rec, "current", s) for s in tasks[job["id"]]["FAIL_TO_PASS"]))
    for path in sorted({e.path for e, _ in candidates if e.path.endswith(".py")}):
        edits_here = [(e, tests) for e, tests in candidates if e.path == path]
        locations = set().union(*(e.locations() for e, _ in edits_here)) - touched
        past = {s for _, tests in edits_here for s in tests}
        source = git(repo, "show", revision + ":" + path).decode()
        for edit, scope in branch_edits(path, source, locations, touched):
            tests = {s for s in past if hit(rec, "earlier", s) & scope & locations}
            if tests:
                yield edit, tests


def eligible(job, tasks, rec):
    if rec["id"] != job["id"] or rec["base"] != job["checkout"]:
        raise ValueError("Different trace")
    current = tasks[job["id"]]
    targets = set(current["FAIL_TO_PASS"])
    if not reproducible(rec, targets):
        return []
    touched = set().union(*(hit(rec, "current", s) for s in targets))
    earlier = {test for k in predecessors(job) for test in tasks[k]["FAIL_TO_PASS"]}
    candidates = []
    for edit in edits(current["patch"]):
        gap = edit.locations() - touched
        if gap:
            tests = {s for s in passed_both(rec, earlier) - targets if gap & hit(rec, "earlier", s)}
            if tests:
                candidates.append((edit, tests))
    return candidates


def classify(current, earlier, targets, tests):
    if (
        not targets
        or not tests
        or current.get("exit") not in (0, 1)
        or not set(targets) <= current["status"].keys()
    ):
        return "unresolved", []
    if any(current["status"][k] == "failed" for k in targets):
        return "request_failed", []
    if current["exit"] or not all(current["status"][k] == "passed" for k in targets):
        return "unresolved", []
    if earlier.get("exit") not in (0, 1) or not set(tests) <= earlier["status"].keys():
        return "unresolved", []
    lost = sorted(k for k in tests if earlier["status"][k] == "failed")
    if lost and earlier["exit"] == 1:
        return "earlier_regression", lost
    if not earlier["exit"] and all(earlier["status"][k] == "passed" for k in tests):
        return "no_detected_loss", []
    return "unresolved", []


def inventory(jobs, tasks, history, traces, repos, branch):
    for k, job in jobs.items():
        if predecessors(job):
            rec = json.loads((traces / (k + ".json")).read_bytes())
            candidates = eligible(job, tasks, rec)
            if branch:
                t = history[k]
                candidates = branches(candidates, job, tasks, rec, repos[t["repo"]], t["landing"])
            for edit, tests in candidates:
                yield k, edit, tests


def run(raw, envs, traces, out, workers, branch):
    check_envs(envs)
    datasets(raw)
    jobs, tasks, history = inputs(raw)
    repos = {n: path for n, path, _ in repositories(raw)}
    queue = list(inventory(jobs, tasks, history, traces, repos, branch))
    print(len(queue), "edits on", len({k for k, _, _ in queue}), "requests", flush=True)

    def check(entry):
        k, edit, tests = entry
        t = history[k]
        data = tasks[k]
        targets = data["FAIL_TO_PASS"]
        if edit.path not in t["paths"]:
            raise ValueError("Unknown file")
        archive = git(repos[t["repo"]], "archive", "--format=tar", jobs[k]["checkout"])
        venv = envs / ("fresh" + runtime_id(t))

        def trial(labels, with_tests):
            patches = ([data["test_patch"]] if with_tests else []) + [data["patch"]]
            return execute(venv, archive, MODULES[t["repo"]], [], labels, patches, edit.omit, trace=False)

        now = trial(targets, True)
        prior = trial(tests, False) if now.get("exit") == 0 else {}
        state, lost = classify(now, prior, targets, tests)
        return dict(
            reader=k,
            mode=edit.mode,
            path=edit.path,
            first=edit.first,
            last=edit.first + len(edit.new) - 1,
            state=state,
            tests=sorted(tests),
            lost=lost,
            failures={s: prior.get("failed", {}).get(s, "unknown") for s in lost},
        )

    with out.open("x") as f, ThreadPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(check, queue):
            print(encode(r), file=f, flush=True)
            print(r["reader"], r["first"], r["state"], len(r["lost"]), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--envs", required=True, type=Path)
    p.add_argument("--traces", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--branch", action="store_true")
    a = p.parse_args()
    run(a.raw.resolve(), a.envs.resolve(), a.traces, a.out, a.workers, a.branch)
