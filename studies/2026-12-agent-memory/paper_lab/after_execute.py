"""Run an unchanged earlier probe in a fresh later checkout, with optional observations."""

import io
import json
import subprocess
import tarfile
import tempfile
from pathlib import Path

from replay_lab.controls import restricted

from .adjudicate import CHECK, identifier
from .after_plan import source
from .choice_checks import POSSIBLE
from .packets import tag
from .survival import change, overlay

TRACE = """
seen = {"module": {}, "call": {}}
paths = {str(root / n): n for n in sys.argv[2:]}
def record_line(frame, event, arg):
    if event == "line":
        k = "module" if frame.f_code.co_name == "<module>" else "call"
        name = paths[frame.f_code.co_filename]
        seen[k].setdefault(name, set()).add(frame.f_lineno)
    return record_line
def observe(frame, event, arg):
    if frame.f_code.co_filename in paths:
        return record_line
"""
EMIT = """
sys.settrace(None)
print("\\n__TRACE__"+json.dumps({k:{f:sorted(s) for f,s in m.items()} for k,m in seen.items()}))
"""


def instrument(text):
    line = '    result = "pass" if trial() else "fail"'
    assert text.count(line) == 1
    prefix, sep, end = text.rpartition("\ntry:\n")
    assert sep and line in end
    return prefix + TRACE + sep + end.replace(line, "    sys.settrace(observe)\n" + line) + EMIT


def invoke(env, root, code, args, timeout):
    try:
        run = restricted(env.resolve(), root, code, *args, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "timeout", b""
    if b"sandbox-exec:" in run.stderr:
        raise RuntimeError("Cannot verify isolation")
    if run.returncode:
        return "unavailable", b""
    return "", run.stdout


def check(env, root, module, program, watch):
    mark = b"\n__OBSERVED__"
    fail, raw = invoke(env, root, program, [module, *watch], 50)
    if fail or mark not in raw:
        return {"status": fail or "unavailable"}
    status = json.loads(raw.rsplit(mark, 1)[1].splitlines()[0])
    assert status in POSSIBLE
    if not watch:
        return {"status": status}
    trace = json.loads(raw.rsplit(b"\n__TRACE__", 1)[1])
    assert set(trace) == {"module", "call"}
    for paths in trace.values():
        assert set(paths).issubset(watch)
        for nums in paths.values():
            assert all(isinstance(v, int) and v >= 1 for v in nums)
            assert nums == sorted(set(nums))
    return {"status": status, "trace": trace}


def later_tests(env, root, module, files):
    mark = b"\n__OUTCOME__"
    err, raw = invoke(env, root, CHECK, [module, *files], 200)
    if err or mark not in raw:
        return dict(error=err or "unavailable")
    result = json.loads(raw.rsplit(mark, 1)[1])
    if result["exit"] not in (0, 1):
        return dict(error="collection", exit=result["exit"])
    return result


def execute(args, item, files, number, *, reverse="", grader=False, watch=()):
    env, archive, module, tests = args
    assert not (watch and grader)
    if archive is None:
        return {"status": "unsafe"}
    with tempfile.TemporaryDirectory(prefix="later-decision-") as path:
        root = Path(path).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as z:
            z.extractall(root, filter="data")
        overlay(root, files, set(tests) | set(item["meta"]["test_paths"]))
        if reverse and not change(root, reverse, True):
            return {"status": "patch_conflict"}
        if grader:
            assert reverse
            if not change(root, item["spec"]["test_patch"], False):
                return dict(error="test_patch_conflict")
            return later_tests(env, root, module, tests)
        program = source(number)
        return check(env, root, module, instrument(program) if watch else program, watch)


def fingerprints(number, body, watch, reverse):
    cmd = source(number)
    return dict(
        number=number,
        probe=tag(cmd),
        variant=identifier(body),
        observer=tag(instrument(cmd)) if watch else "",
        watch=list(watch),
        reversal=tag(reverse) if reverse else "",
    )
