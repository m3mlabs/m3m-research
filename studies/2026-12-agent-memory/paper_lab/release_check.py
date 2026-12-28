"""Re-run archived production edits behind the repository's unmodified public tests."""

import argparse
import json
import tempfile
from pathlib import Path

from replay_lab.controls import restricted

from .collect import sha, write
from .design import ROOT, plan
from .effects import DEST, data
from .handoff import previous
from .history import digest, sources
from .judge import control
from .score import get, integrity, table

CODE = """
import sys, os, io, resource, contextlib, unittest, json
resource.setrlimit(resource.RLIMIT_CPU,(4,5))
resource.setrlimit(resource.RLIMIT_FSIZE,(2**20,2**20))
resource.setrlimit(resource.RLIMIT_NOFILE,(96,96))
sys.path.insert(0,os.getcwd())
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    suite=unittest.defaultTestLoader.loadTestsFromName("tests.test_delivery.Envelope")
    result=unittest.TestResult()
    suite.run(result)
    failed=[case.id().split(".")[-1] for case,_ in result.errors+result.failures]
    assert result.testsRun==2 and not result.skipped
    assert set(failed)<={"test_preview","test_wire"}
print(json.dumps(dict(preview=int("test_preview" not in failed),wire=int("test_wire" not in failed))))
"""


def check(files):
    with tempfile.TemporaryDirectory(prefix="original-tests-") as dest:
        root = Path(dest).resolve()
        for name, text in files.items():
            p = (root / name).resolve()
            assert p.is_relative_to(root) and p.suffix == ".py"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        output = restricted((ROOT / ".venv").resolve(), root, CODE, timeout=12)
        if output.returncode:
            raise RuntimeError(output.stderr[:300])
        return json.loads(output.stdout)


def original(c):
    return {k: v for k, v in sources(c)[0].items() if k.startswith("tests/") and k.endswith(".py")}


def restore(c, edit):
    return {**{k: v for k, v in edit.items() if not k.startswith("tests/")}, **original(c)}


def calibrate(cases):
    for domain in sorted({c["domain"] for c in cases}):
        case = next(c for c in cases if c["domain"] == domain)
        base = {k: v for snap in sources(case) for k, v in snap.items() if k.endswith(".py")}
        for name, settings, want in [("stub", None, 0), ("left", 0, 1), ("right", 1, 1)]:
            job = restore(
                case, base if settings is None else dict(base, **control(case, [settings] * 6))
            )
            score = check(job)
            assert score == dict(preview=1, wire=want)
            yield dict(domain=domain, id=case["id"], test=name, hash=digest(job), **score)


def main(root):
    cases = plan()
    table(DEST / "original-controls.csv", calibrate(cases))
    jobs = {r["id"]: r for r in cases}
    attempts = data("sessions")
    stamps = []
    for r in attempts:
        k, a = r["id"], r["arm"]
        folder = previous(root / k / a)
        assert integrity(folder)["hashes"]["source.json"] == r["submission_hash"]
        edited = get(folder / "source.json")
        source = restore(jobs[k], edited)
        head = dict(
            id=k,
            arm=a,
            restored=digest(source),
            test_hash=digest(original(jobs[k])),
            modified=int(source != edited),
            runner=sha(Path(__file__)),
        )
        dest = folder / "original.json"
        if not dest.exists():
            write(
                dest,
                dict(
                    **head, **check(source), **{"repeat_" + k: v for k, v in check(source).items()}
                ),
            )
        verdict = get(dest)
        assert all(verdict[key] == val for key, val in head.items())
        stamps.append(verdict)
        if len(stamps) % 80 == 0:
            print(len(stamps), flush=True)
    assert len(stamps) == 480
    table(DEST / "original-checks.csv", stamps)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, type=Path)
    main(p.parse_args().root)
