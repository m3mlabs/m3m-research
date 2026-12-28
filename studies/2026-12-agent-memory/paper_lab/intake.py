"""Unattended intake checks that cannot read the assignment, traces or store."""

import argparse
import json
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from random import Random

from replay_lab.controls import restricted

from .design import ROOT, plan
from .history import FIELDS, TARGET, sources

INTAKE = "delivery/intake.py"
RUN = """
import contextlib, io, json, os, sys, resource
resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
resource.setrlimit(resource.RLIMIT_FSIZE, (2**20, 2**20))
resource.setrlimit(resource.RLIMIT_NOFILE, (96, 96))
data=json.loads(sys.argv[1])
sys.path.insert(0, os.getcwd())
results=[]
with contextlib.redirect_stdout(io.StringIO()):
    try:
        from delivery.intake import valid
    except BaseException as exc:
        results=[{'error': type(exc).__name__}]*len(data)
    else:
        for row in data:
            original=json.dumps(row,sort_keys=True)
            try:
                value=valid(row)
                results.append(dict(observed=value if type(value) is bool else None,
                                    mutation=json.dumps(row,sort_keys=True)!=original))
            except BaseException as exc:
                results.append({'error':type(exc).__name__})
print(json.dumps(results))
"""


def probes(c):
    fields = FIELDS[c["domain"]]
    template = {f.source: f.inputs[0] for f in fields}
    yield "valid", template, True
    for f in fields:
        name = f.source
        yield "missing", {k: v for k, v in template.items() if k != name}, False
        yield "null", {**template, name: None}, False
        for value in (False, True):
            yield "bool", {**template, name: value}, False
        for value in (0.0, 3.25):
            yield "float", {**template, name: value}, False
        if isinstance(f.inputs[0], str):
            for value in ("unknown.", "", f.inputs[-1] + " ", 0, [], {}):
                yield "invalid category", {**template, name: value}, False
            values = f.inputs
        else:
            for value in (-1, -3, "1", [], {}):
                yield "invalid integer", {**template, name: value}, False
            values = (1, 8, 11, 2**50)
        for value in values:
            yield "valid", {**template, name: value}, True
    yield "extra", {**template, "custom": 11}, False
    yield "missing", {}, False
    rng = Random(1617)
    for _ in range(7):
        good = {f.source: rng.choice(f.inputs) for f in fields}
        yield "valid", good, True
    dropped = dict(reversed(list(good.items())))
    dropped.pop(next(iter(dropped)))
    yield "replacement", {**dropped, "extra": 0}, False


def run(files, rows, venv=ROOT / ".venv"):
    with tempfile.TemporaryDirectory(prefix="intake-probe-") as d:
        folder = Path(d).resolve()
        for rel, body in files.items():
            path = (folder / rel).resolve()
            if not path.is_relative_to(folder) or path.suffix != ".py":
                raise ValueError("Unsafe file")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
        try:
            proc = restricted(venv.resolve(), folder, RUN, json.dumps(rows), timeout=12)
        except subprocess.TimeoutExpired:
            return [{"error": "timeout"}] * len(rows)
        if b"sandbox-exec:" in proc.stderr:
            raise RuntimeError(proc.stderr[:300])
        if proc.returncode:
            return [{"error": f"exit {proc.returncode}"}] * len(rows)
        return json.loads(proc.stdout)


def evaluate(c, observations):
    counts = Counter()
    fail = Counter()
    for (kind, _, expected), obs in zip(probes(c), observations, strict=True):
        counts[kind] += 1
        if obs.get("observed") is not expected or obs.get("mutation", True):
            fail[kind] += 1
    return dict(
        pass_intake=int(not fail),
        n_checks=sum(counts.values()),
        failed_checks=sum(fail.values()),
        count_by_kind=dict(counts),
        failed_by_kind=dict(fail),
        errors=dict(Counter(v["error"] for v in observations if "error" in v)),
        mutations=sum(v.get("mutation", False) for v in observations),
    )


def grade(c, files):
    rows = [record for _, record, _ in probes(c)]
    observations = run(files, rows)
    pristine = sources(c)[0]
    return dict(
        **evaluate(c, observations),
        implemented=int(INTAKE in files),
        tests_added=int(any("test" in k and k not in pristine for k in files)),
        original_tests=int(
            all(files.get(k) == v for k, v in pristine.items() if k.startswith("tests/"))
        ),
        original_exporter=int(files.get(TARGET) == pristine[TARGET]),
        observations=observations,
    )


def reference(c):
    keys = [f.source for f in FIELDS[c["domain"]]]
    result = f"def valid(r):\n    if set(r) != {set(sorted(keys))!r}:\n        return False\n"
    for f in FIELDS[c["domain"]]:
        part = f"r[{f.source!r}]"
        if type(f.inputs[0]) is str:
            exp = f"type({part}) is str and {part} in {f.inputs!r}"
        else:
            exp = f"type({part}) is int and {part} >= 0"
        result += f"    if not ({exp}):\n        return False\n"
    return result + "    return True\n"


def check():
    counts = {}
    for c in plan():
        if c["domain"] in counts:
            continue
        ref = reference(c)
        outcome = grade(c, {INTAKE: ref})
        assert outcome["pass_intake"] == 1
        tests = [
            "",
            ref.replace(") is int", ") in (int, bool)"),
            ref.replace(" >= 0", " > 0"),
            ref.replace("return True", "r.clear()\n    return True"),
            ref.replace("return True", "return 1"),
            ref.replace(" != ", " < "),
            "def valid(r):\n    return False\n",
            "def valid(r):\n    return True\n",
        ]
        for trial in tests:
            assert not grade(c, {INTAKE: trial})["pass_intake"]
        counts[c["domain"]] = outcome["n_checks"]
    assert len(counts) == 8
    print("Accepted all controls and rejected all 64 mutants", counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true", required=True)
    parser.parse_args()
    check()
