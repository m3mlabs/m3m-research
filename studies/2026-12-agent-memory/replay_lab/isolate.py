"""For a strengthened regression test, re-run the failing variant with its older expectations."""

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git

from .catalog import encode
from .challenges import contrast, validated
from .consequences import Edit, inventory
from .dataset import rows
from .exercise import check_envs, execute, inputs, predecessors
from .fresh import MODULES, runtime_id
from .replicate import outcome, scheduled, signature
from .sources import RAW, datasets, repositories


def body(src, name):
    found = [f for f in ast.parse(src).body if isinstance(f, ast.FunctionDef) and f.name == name]
    if len(found) != 1 or found[0].decorator_list:
        return None
    f = found[0]
    return (
        ast.dump(f),
        f.lineno,
        tuple(src.decode().splitlines(keepends=True)[f.lineno - 1 : f.end_lineno]),
    )


def prior_version(path, name, before, integrated, later):
    """Only transplant an unambiguous previous function onto an unchanged later test."""
    v0, v1, v2 = (body(s, name) for s in (before, integrated, later))
    if not v0 or not v1 or not v2 or v0[0] == v1[0] or v1[0] != v2[0]:
        return None
    return Edit(path, v2[1], v0[2], v2[2])


def run(raw, envs, receipts, out, workers):
    check_envs(envs)
    datasets(raw)
    jobs, tasks, history = inputs(raw)
    repos = {n: path for n, path, _ in repositories(raw)}
    hits = scheduled(
        rows(receipts, "branch"), inventory(jobs, tasks, history, receipts / "impact", repos, True)
    )
    verified = {signature(p) for p in validated(tasks, hits, rows(receipts, "verified"))}
    queue = []
    for k, group in hits.items():
        repo = repos[history[k]["repo"]]
        for p, edit in group:
            if signature(p) not in verified:
                continue
            for w in predecessors(jobs[k]):
                for test in sorted(set(p["lost"]).intersection(tasks[w]["FAIL_TO_PASS"])):
                    path, name = test.split("::", 1)
                    start = jobs[w]["checkout"]
                    if not git(repo, "ls-tree", start, "--", path):
                        continue
                    files = (
                        git(repo, "show", rev + ":" + path)
                        for rev in (start, history[w]["landing"], jobs[k]["checkout"])
                    )
                    revert = prior_version(path, name, *files)
                    if revert:
                        queue.append((k, w, test, edit, revert))

    def check(entry):
        k, w, test, edit, revert = entry
        t = history[k]
        archive = git(repos[t["repo"]], "archive", "--format=tar", jobs[k]["checkout"])
        venv = envs / ("fresh" + runtime_id(t))

        def measure(edits):
            def apply(root):
                for e in edits:
                    e.omit(root)

            r = execute(
                venv, archive, MODULES[t["repo"]], [], [test], [tasks[k]["patch"]], apply, trace=False
            )
            failed = outcome(r, {test})
            return "unresolved" if failed is None else ("failed" if failed else "passed")

        controls = [measure([revert]) for _ in range(2)]
        after = [measure([edit]) for _ in range(2)]
        before = [measure([edit, revert]) for _ in range(2)]
        state = contrast(controls, after, before)
        return dict(
            earlier=w,
            reader=k,
            test=test,
            path=edit.path,
            mode=edit.mode,
            first=edit.first,
            last=edit.first + len(edit.new) - 1,
            state=state,
            control=controls,
            after=after,
            before=before,
        )

    with out.open("x") as f, ThreadPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(check, queue):
            print(encode(result), file=f, flush=True)
            print(result["earlier"], result["reader"], result["first"], result["state"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--receipts", type=Path, default=RAW.parent / "replay-exercise-v1")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    run(a.raw.resolve(), a.envs.resolve(), a.receipts.resolve(), a.out, a.workers)
