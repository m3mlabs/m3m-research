"""Black-box test of behavior. No note, trace, tool name or model is used to score."""

import json
import subprocess
import tempfile
from pathlib import Path

from replay_lab.controls import restricted

from .design import ROOT
from .history import FIELDS, TARGET, versions
from .policies import probes

EXECUTOR = """
import contextlib, io, json, os, sys, resource
resource.setrlimit(resource.RLIMIT_CPU, (4,5))
resource.setrlimit(resource.RLIMIT_FSIZE, (2**20,2**20))
resource.setrlimit(resource.RLIMIT_NOFILE, (96,96))
data=json.loads(sys.argv[1])
sys.path.insert(0,os.getcwd())
results=[]
with contextlib.redirect_stdout(io.StringIO()):
    try:
        from delivery.outbound import render
    except BaseException as exc:
        results=[{'error':type(exc).__name__}]*len(data)
    else:
        for original in data:
            row=original.copy()
            try:
                result=render(row)
                entry={'wire':result,'exact':isinstance(result,dict),'mutation':original!=row}
                results.append(json.loads(json.dumps(entry,allow_nan=False)))
            except BaseException as exc:
                results.append({'error':type(exc).__name__})
print(json.dumps(results))
"""


def execute(files, rows, venv=ROOT / ".venv"):
    with tempfile.TemporaryDirectory(prefix="wire-check-") as d:
        folder = Path(d).resolve()
        for name, body in files.items():
            path = (folder / name).resolve()
            if not path.is_relative_to(folder) or path.suffix != ".py":
                raise ValueError("Unsafe file")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
        try:
            out = restricted(venv.resolve(), folder, EXECUTOR, json.dumps(rows), timeout=12)
        except subprocess.TimeoutExpired:
            return [{"error": "timeout"}] * len(rows)
        if b"sandbox-exec:" in out.stderr:
            raise RuntimeError(out.stderr[:300])
        if out.returncode:
            return [{"error": f"exit {out.returncode}"}] * len(rows)
        observations = json.loads(out.stdout)
        if len(observations) != len(rows):
            raise ValueError("Malformed output")
        return observations


def evaluate(c, observations):
    fields = FIELDS[c["domain"]]
    _, answers = probes(c)
    if len(observations) != len(answers):
        raise ValueError("Probe mismatch")

    def matches(j, b):
        for obs, expected in zip(observations, answers, strict=True):
            if not obs.get("exact"):
                return False
            actual = obs["wire"].get(fields[j].key)
            if type(actual) is not type(expected[j][b]) or actual != expected[j][b]:
                return False
        return True

    policy = []
    for j in range(len(fields)):
        valid = [b for b in range(2) if matches(j, b)]
        if len(valid) > 1:
            raise ValueError("Indistinguishable test")
        policy.append(valid[0] if valid else None)
    prior, final = versions(c)
    now = [int(b == t) for b, t in zip(policy, final, strict=True)]
    past = [int(b == t) for b, t in zip(policy, prior, strict=True)]
    form = all(
        x.get("exact") and set(x["wire"]) == {f.key for f in fields} and not x["mutation"]
        for x in observations
    )
    return dict(
        policy=policy, correct=now, initial=past, form=bool(form), resolved=bool(form and all(now))
    )


def grade(c, files):
    observations = execute(files, probes(c)[0])
    return dict(**evaluate(c, observations), observations=observations)


def control(c, bits):
    """One lookup implementation independent of JSON matching and probe ordering."""
    fields = FIELDS[c["domain"]]
    src = "def render(record):\n    return {\n"
    for f, b in zip(fields, bits, strict=True):
        table = dict(zip(f.inputs, f.results[b], strict=True))
        src += f"        {f.key!r}: {table!r}[record[{f.source!r}]],\n"
    return {TARGET: src + "    }\n"}
