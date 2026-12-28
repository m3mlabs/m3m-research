"""Trace the CPU stop in M105 without extending a limit or using a score directory."""

import argparse
import io
import re
import signal
import subprocess
import tarfile
import tempfile
from pathlib import Path

from field_lab.history import git
from replay_lab.controls import restricted

from .adjudicate import CHECK
from .collect import write
from .effects import DEST, data, lines_of
from .packets import tag
from .real import population, runtime
from .score import get
from .survival import check_env
from .ticket_sites import ARMS, fetch

ID = "sympy__sympy-21602"
LABELS = ("opening", "integrated", *ARMS)
MODULE = "sympy/solvers/solveset.py"
TEST = "sympy/solvers/tests/test_solveset.py"
HOOKS = """
import time
seen=open('.case-events','x')
def tick(begin, nodeid):
    print(json.dumps([begin, nodeid, round(time.process_time(),4)]), file=seen, flush=True)

class Events:
    def pytest_runtest_logstart(self, nodeid, location):
        tick(True, nodeid)
    def pytest_runtest_logfinish(self, nodeid, location):
        tick(False, nodeid)
"""
PROGRAM = CHECK.replace("class Events:", HOOKS)


def trial(args, item, state, files, focus):
    venv, tree, module, paths = args
    assert module == "sympy" and paths == [TEST]
    assert "(140,140)" in PROGRAM and signal.SIGXCPU == 24
    with tempfile.TemporaryDirectory(prefix="solver-check-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(tree)) as stream:
            stream.extractall(root, filter="data")
        for kind in ["test_patch", "patch"] if state == "integrated" else ["test_patch"]:
            git(
                root,
                "apply",
                "--no-index",
                "--whitespace=nowarn",
                "-",
                data=item["spec"][kind].encode(),
            )
        if state in ARMS:
            assert set(files) == {MODULE}
            path = root / MODULE
            assert path.is_file() and path.resolve() == path and len(files[MODULE]) < 4 * 1024**2
            path.write_text(files[MODULE])
        if focus:
            assert re.fullmatch(re.escape(TEST) + r"::test_\w+", focus)
        try:
            p = restricted(venv.resolve(), root, PROGRAM, module, focus or TEST, timeout=200)
        except subprocess.TimeoutExpired:
            result = dict(error="timeout")
        else:
            if b"sandbox-exec:" in p.stderr:
                raise RuntimeError("Sandbox unavailable")
            if p.returncode or b"\n__OUTCOME__" not in p.stdout:
                result = dict(error="exit", code=p.returncode)
            else:
                import json

                result = json.loads(p.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
                assert result["exit"] in (0, 1)
        log = root / ".case-events"
        assert log.is_file() and log.resolve() == log and log.stat().st_size < 1024**2
        return dict(result=result, events=list(read_events(log)))


def read_events(path):
    import json

    for line in path.read_text().splitlines():
        yield json.loads(line)


def compress(payload, names):
    from .selector_evidence import encode

    keys = {tag(ID + "\0" + name): name for name in payload["result"].get("outcomes", {})}
    ordered = [keys.get(q, q) for q in names]
    events = payload["events"]
    timeline = []
    for i, (begin, name, clock) in enumerate(events):
        sig = tag(ID + "\0" + name)
        assert sig in names and begin == (i % 2 == 0)
        if begin:
            timeline.append([names.index(sig), clock])
        else:
            assert timeline[-1][0] == names.index(sig)
            timeline[-1].append(clock)
    unfinished = events[-1][1] if len(events) % 2 else None
    return dict(grade=encode(ordered, payload["result"]), timeline=timeline, open=unfinished)


def run(parent):
    check_env(parent)
    home = parent / "ticket-stop"
    home.mkdir(exist_ok=True)
    item = population()[ID]
    task = runtime(item, parent)
    tests = next(s for s in lines_of("test-evidence") if s["id"] == ID)
    labels = {row["arm"]: row for row in data("ticket-repairs") if row["id"] == ID}
    changes = {a: fetch(parent, item, r) for a, r in labels.items()}

    def repeat(focus):
        label = tag(focus) if focus else "full"
        results = []
        for i, order in enumerate((LABELS, LABELS[::-1])):
            for state in order:
                path = home / f"{label}-{i}-{state}.json"
                if not path.is_file():
                    value = trial(task, item, state, changes.get(state), focus)
                    write(path, value)
                one = compress(get(path), tests["names"])
                print(
                    label[:8],
                    i,
                    state,
                    one["open"],
                    one["grade"].get("error"),
                    len(one["timeline"]),
                    flush=True,
                )
                results.append(
                    dict(
                        id=ID,
                        focus=focus,
                        rep=i,
                        state=state,
                        patch=labels[state]["patch"] if state in labels else None,
                        **one,
                    )
                )
        return results

    trials = repeat(None)
    for selector in sorted({v["open"] for v in trials if v["open"]}):
        trials.extend(repeat(selector))
    from .score import lines

    lines(DEST / "ticket-stop.jsonl", trials)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(p.parse_args().root.resolve())
