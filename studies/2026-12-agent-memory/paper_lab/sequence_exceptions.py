"""Identify the exception type where the historical checks stopped or resumed."""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

from replay_lab.controls import PACKAGES, profile
from replay_lab.fresh import MODULES

from .effects import DEST, data
from .packets import tag
from .real import envs
from .score import lines
from .sequence import checkout, verify
from .survival import check_env

# Instrument only the exception handler, after the original decision program has run.
DETAIL = """
    reason = dict(name=type(e).__name__,
        circular="circular import" in str(e),
        health="HealthCheck" in str(e),
        recursion="recursion" in str(e).lower(),
        large="too_large" in str(e) or "too large" in str(e),
        argument="required positional argument" in str(e) or "required keyword-only" in str(e))
    print("__KIND__" + json.dumps(reason))
"""


EXTRA = """
    reason.update(filtered="filter_too_much" in str(e), slow="too_slow" in str(e))
"""


def exception(venv, repo, script, package, health=False):
    mark = "except BaseException as e:\n"
    assert script.count(mark) == 1
    record = DETAIL.replace("    print(", EXTRA + "    print(") if health else DETAIL
    instrumented = script.replace(mark, mark + record)
    with tempfile.TemporaryDirectory(prefix="kind-") as tmp:
        scratch = Path(tmp).resolve()
        access = profile(venv, scratch)
        access += "\n(allow file-read* (subpath " + json.dumps(str(repo)) + "))"
        access += "\n(deny file-read* (subpath " + json.dumps(str(repo / ".git")) + "))"
        env = dict(
            PATH="/usr/bin:/bin",
            HOME=str(scratch),
            TMPDIR=str(scratch),
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            OPENBLAS_NUM_THREADS="1",
            LANG="en_US.UTF-8",
        )
        proc = subprocess.run(
            [
                "/usr/bin/sandbox-exec",
                "-p",
                access,
                venv / "bin/python",
                "-I",
                "-B",
                "-c",
                instrumented,
                package,
            ],
            stdin=subprocess.DEVNULL,
            cwd=repo,
            env=env,
            capture_output=True,
            timeout=50,
        )
        assert proc.returncode == 0 and b"sandbox-exec:" not in proc.stderr
        status = json.loads(proc.stdout.rsplit(b"\n__OBSERVED__", 1)[1].splitlines()[0])
        payload = [
            json.loads(line[8:])
            for line in proc.stdout.splitlines()
            if line.startswith(b"__KIND__")
        ]
        assert len(payload) == int(status not in ("pass", "fail"))
        if payload:
            detail = payload[0]
            assert re.fullmatch("[a-zA-Z_][a-zA-Z0-9_]{0,70}", detail["name"])
            fields = {"name", "circular", "health", "recursion", "large", "argument"}
            assert set(detail) == (fields | {"filtered", "slow"} if health else fields)
            assert all(isinstance(v, bool) for k, v in detail.items() if k != "name")
        return dict(status=status, detail=payload[0] if payload else None, probe=tag(instrumented))


def main(parent):
    items, _, sequence, programs = verify()
    check_env(parent)
    packages = PACKAGES | MODULES
    environments = envs(parent)
    states = {r["head"]: r for r in sequence}
    entries = []
    for r in data("sequence-events"):
        if r["event"] not in ("departure", "recovery", "other_nonpass"):
            continue
        repo = r["project"]
        code = int(r["code"])
        for col, key in (("parent", "prior"), ("head", "first")):
            rev = r[col]
            state = states[rev]
            assert state["tree"] == "checked" and state["repo"] == repo
            with tempfile.TemporaryDirectory(prefix="seq-explain-") as place:
                dest, g = checkout(Path(place).resolve(), items[r["id"]]["mirror"], state)
                assert not g("status", "--porcelain")
                venv = environments[tuple(state["environment"])]
                job = dict(
                    event=r["head"],
                    code=code,
                    revision=rev,
                    original=r[key],
                    program=tag(programs[code]),
                )
                results = [exception(venv, dest, programs[code], packages[repo]) for _ in range(2)]
                assert not g("status", "--porcelain")
                entries.append(dict(**job, results=results))
                print(
                    code,
                    rev[:10],
                    r[key],
                    results[0]["status"],
                    results[0]["detail"],
                    results[0] == results[1],
                    flush=True,
                )
    lines(DEST / "sequence-exceptions.jsonl", entries)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    main(p.parse_args().root.resolve())
