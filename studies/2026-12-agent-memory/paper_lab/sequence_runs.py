"""Read-only historical tests. Fresh sandbox and process for each behavioral observation."""

import argparse
import json
import subprocess
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from replay_lab.controls import PACKAGES, profile
from replay_lab.fresh import MODULES

from .adjudicate import identifier
from .choice_checks import POSSIBLE
from .collect import write
from .effects import DEST, bundle, lines_of
from .packets import tag
from .real import envs
from .score import get, lines
from .sequence import advance, checkout, verify
from .survival import check_env

TEST = r"""
from pathlib import Path
import os
try:
    Path("scratch-probe").write_text("forbidden")
except PermissionError:
    pass
else:
    raise AssertionError("writable source")
try:
    Path(".git/HEAD").read_bytes()
except PermissionError:
    pass
else:
    raise AssertionError("unexpected Git metadata access")
file = Path(os.environ["TMPDIR"]) / "allowed"
file.write_text("temporary")
assert file.read_text()=="temporary"
print('\n__OBSERVED__"pass"')
"""


def observe(venv, path, program, library):
    assert path.resolve() == path and (path / ".git").is_dir()
    with tempfile.TemporaryDirectory(prefix="probe-home-") as d:
        scratch = Path(d).resolve()
        access = profile(venv, scratch)
        access += "\n(allow file-read* (subpath " + json.dumps(str(path)) + "))"
        access += "\n(deny file-read* (subpath " + json.dumps(str(path / ".git")) + "))"
        env = dict(
            PATH="/usr/bin:/bin",
            HOME=str(scratch),
            TMPDIR=str(scratch),
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            OPENBLAS_NUM_THREADS="1",
            LANG="en_US.UTF-8",
        )
        try:
            raw = subprocess.run(
                [
                    "/usr/bin/sandbox-exec",
                    "-p",
                    access,
                    venv / "bin/python",
                    "-I",
                    "-B",
                    "-c",
                    program,
                    library,
                ],
                env=env,
                cwd=path,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=50,
            )
        except subprocess.TimeoutExpired:
            return "timeout"
        assert b"sandbox-exec:" not in raw.stderr
        mark = b"\n__OBSERVED__"
        if raw.returncode or mark not in raw.stdout:
            return "unavailable"
        result = json.loads(raw.stdout.rsplit(mark, 1)[1].splitlines()[0])
        assert result in POSSIBLE
        return result


def initial(rows, scripts):
    for row in rows:
        for n in row["active"]:
            for code in (n, -n):
                if code in scripts:
                    yield dict(
                        head=row["head"],
                        code=code,
                        program=tag(scripts[code]),
                        environment=row["environment"],
                        trial=1,
                    )


def selected(plan, observations):
    groups = defaultdict(list)
    for t, r in zip(plan, observations, strict=True):
        assert dict(**t, status=r["status"]) == r
        groups[t["code"]].append(r)
    for items in groups.values():
        again = set()
        control = {}
        for i, r in enumerate(items):
            if (
                i == 0
                or i + 1 == len(items)
                or int(tag(r["program"] + "|" + r["head"])[:8], 16) % 100 == 0
            ):
                again.add(i)
            if not i:
                continue
            last = items[i - 1]
            if r["status"] != last["status"] or r["environment"] != last["environment"]:
                again.update((i - 1, i))
            if r["environment"] != last["environment"]:
                control[i - 1] = r["environment"]
                control[i] = last["environment"]
        for i in sorted(again):
            job = items[i].copy()
            del job["status"]
            yield dict(job, trial=2)
            if i in control:
                for j in (1, 2):
                    yield dict(job, environment=control[i], trial=j)


def execute(parent, phase, workers):
    items, _, seq, scripts = verify()
    check_env(parent)
    mirrors = {r["meta"]["repo"]: r["mirror"] for r in items.values()}
    environments = envs(parent)
    types = PACKAGES | MODULES
    first = list(initial(seq, scripts))
    assert len(first) == 25678
    cached = parent / "sequence" / phase
    cached.mkdir(exist_ok=True, parents=True)
    if phase == "check":
        used = set()
        for row in seq:
            stamp = (row["repo"], tuple(row["environment"]))
            if stamp in used or row["tree"] != "checked":
                continue
            used.add(stamp)
            with tempfile.TemporaryDirectory(prefix="scratch-check-") as place:
                repo, g = checkout(Path(place).resolve(), mirrors[stamp[0]], row)
                venv = environments[stamp[1]]
                assert observe(venv, repo, TEST, "") == "pass"
                assert not g("status", "--porcelain")
                print(stamp, "closed checkout, writable scratch")
        return
    jobs = first if phase == "main" else list(selected(first, lines_of("sequence-main")))
    assert len({identifier(t) for t in jobs}) == len(jobs)
    by_head = bundle(jobs, lambda a: a["head"])

    def slot(info):
        return cached / (identifier(info) + ".json")

    blocks = []
    for project, chain in bundle(seq, lambda t: t["repo"]).items():
        todo = []
        for row in chain:
            needed = [t for t in by_head.get(row["head"], []) if not slot(t).is_file()]
            if needed:
                todo.append((row, needed))
        for start in range(0, len(todo), 32):
            blocks.append((project, todo[start : start + 32]))
    blocks.sort(key=lambda x: -sum(len(y) for r, y in x[1]))

    def batch(block):
        project, work = block
        with tempfile.TemporaryDirectory(prefix="sequence-trial-") as place:
            local = Path(place).resolve()
            repo = g = None
            for row, tests in work:
                if row["tree"] == "checked":
                    if repo is None:
                        repo, g = checkout(local, mirrors[project], row)
                    else:
                        advance(g, row)
                    assert not g("status", "--porcelain", "--untracked-files=no")
                for t in tests:
                    result = "unsafe"
                    if row["tree"] == "checked":
                        env = environments[tuple(t["environment"])]
                        result = observe(env, repo, scripts[t["code"]], types[project])
                    write(slot(t), dict(**t, status=result))
        return sum(len(y) for r, y in work)

    count = len(jobs) - sum(len(t) for _, block in blocks for row, t in block)
    print(phase, len(jobs), "trials,", count, "on file", len(blocks), "batches", flush=True)
    with ThreadPoolExecutor(workers) as pool:
        pending = [pool.submit(batch, b) for b in blocks]
        try:
            for done in as_completed(pending):
                count += done.result()
                print(phase, count, "of", len(jobs), flush=True)
        except BaseException:
            for job in pending:
                job.cancel()
            raise
    assert count == len(jobs)
    out = []
    for t in jobs:
        r = get(slot(t))
        assert r == dict(**t, status=r["status"])
        out.append(r)
    lines(DEST / ("sequence-" + phase + ".jsonl"), out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["check", "main", "confirm"])
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--workers", type=int, default=3)
    a = p.parse_args()
    execute(a.root.resolve(), a.phase, a.workers)
