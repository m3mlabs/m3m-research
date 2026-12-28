"""Trace four developer accounts against pinned Git objects, then run isolated checks."""

import argparse
import csv
import io
import json
import tarfile
import tempfile
from pathlib import Path

from field_lab.history import digest, git, show
from replay_lab.controls import restricted
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety
from review.intent_cases import categorical, samples, settings

from .design import ROOT
from .score import lines

# Same probe in both historical versions. No author, comment or test body is exported.
PROGRAM = r"""
import collections, io, json, os, resource, sys
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(40,40))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
name, backend, trace = sys.argv[1:]
sys.path[:0]=[str(Path.cwd()/'src'),str(Path.cwd())]
root=Path.cwd()
data=dict(version='.'.join(map(str,sys.version_info[:3])))
def verify(package):
    assert Path(package.__file__).resolve().is_relative_to(root)
if name=="sympy":
    os.environ["SYMPY_GROUND_TYPES"]=backend
    import gmpy2,mpmath,sympy
    verify(sympy)
    from sympy.core.compatibility import GROUND_TYPES
    from sympy.integrals.tests.test_integrals import test_issue_14027
    assert GROUND_TYPES==backend
    data.update(gmpy=gmpy2.version(),mpmath=mpmath.__version__,backend=GROUND_TYPES)
    calls=collections.Counter()
    def record(frame,event,arg):
        if event=='call' and frame.f_code.co_name=='gcd' and frame.f_code.co_filename.endswith('/gmpyintegerring.py'):
            types=' '.join(type(frame.f_locals[x]).__name__ for x in ('a','b'))
            calls[types]+=1
    if int(trace):
        sys.setprofile(record)
    data.update(result="pass")
    try:
        test_issue_14027()
    except Exception as ex:
        frame=ex.__traceback__
        while frame.tb_next:
            frame=frame.tb_next
        code=frame.tb_frame.f_code
        data.update(result=type(ex).__name__,file=Path(code.co_filename).name,
                    function=code.co_name,line=frame.tb_lineno)
    finally:
        sys.setprofile(None)
    data["gcd"]=dict(calls)
elif name=="attrs":
    import attr
    verify(attr)
    @attr.s(frozen=True)
    class Parent:
        x=attr.ib()
    @attr.s
    class Child(Parent):
        y=attr.ib()
    inst=Child(1,2)
    for field in ("x","y"):
        try:
            setattr(inst,field,3)
        except attr.exceptions.FrozenInstanceError:
            data[field]="frozen"
        else:
            data[field]="mutable"
    data["final"]=[inst.x,inst.y]
else:
    assert name=="click"
    import click,click._termui_impl as ui
    verify(click)
    ui.isatty=lambda _:True
    class Clock:
        @staticmethod
        def time():
            return 40.
    ui.time=Clock
    f=io.StringIO()
    with click.progressbar(range(4),file=f,show_percent=True) as bar:
        data["zero"]=" 0%" in f.getvalue()
        data["initial"]=len(f.getvalue())
        assert list(bar)==list(range(4))
    data["complete"]="100%" in f.getvalue()
print("\n__CASE__"+json.dumps(data,sort_keys=True))
"""


def source(repo, item, case):
    start = item["opening_base"]
    end = item["landing"]
    parent = show(repo, "rev-parse", end + "^1")
    assert (parent == start) == (case["name"] != "lintr")
    assert show(repo, "merge-base", start, parent) == start
    events = case["events"]
    earlier = case["earlier"]
    assert all(show(repo, "merge-base", rev, start) == rev for rev in earlier)
    for rev in (start, end):
        assert safety(repo, rev) == "checked"
    documents = []
    for stage, filename, lo, hi in case["lines"]:
        rev = dict(base=start, end=end, parent=parent).get(stage, stage)
        obj = show(repo, "rev-parse", f"{rev}:{filename}")
        blob = git(repo, "cat-file", "blob", obj)
        sample = blob.splitlines(keepends=True)[lo - 1 : hi]
        assert len(sample) == hi + 1 - lo
        documents.append(
            dict(
                commit=rev,
                file=filename,
                first=lo,
                last=hi,
                blob=obj,
                sha=digest(blob),
                selected=digest(b"".join(sample)),
            )
        )
    if case["name"] == "lintr":
        raw = git(repo, "blame", "--line-porcelain", "-L", "28,28", start, "--", case["file"])
        assert raw.splitlines()[0] == (earlier[0] + " 31 28 1").encode()
    return dict(
        task=item["id"],
        events=events,
        opening=start,
        parent=parent,
        integrated=end,
        ancestors=earlier,
        earlier_dates=[int(show(repo, "log", "-1", "--format=%ct", rev)) for rev in earlier],
        earlier_messages=[digest(git(repo, "log", "-1", "--format=%B", rev)) for rev in earlier],
        documents=documents,
    )


def trial(env, repo, item, case, job):
    name = case["name"]
    end = item["landing"]
    rev = end if job["phase"] == "end" else item["opening_base"]
    archive = git(repo, "archive", "--format=tar", rev)
    with tempfile.TemporaryDirectory(prefix="historical-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(root, filter="data")
        file = root / case["file"]
        assert file.resolve() == file
        raw = file.read_bytes()
        assert raw == git(repo, "cat-file", "blob", rev + ":" + case["file"])
        if name == "sympy":
            tests = "sympy/integrals/tests/test_integrals.py"
            assert (root / tests).resolve() == root / tests
            (root / tests).write_bytes(git(repo, "cat-file", "blob", end + ":" + tests))
            if job["toggle"]:
                old = b"mapping.get(gen)**(e/eg)"
                new = b"mapping.get(gen)**int(e/eg)"
                if rev == end:
                    old, new = new, old
                assert raw.count(old) == 1 and not raw.count(new)
                file.write_bytes(raw.replace(old, new))
        edited = digest(file.read_bytes())
        proc = restricted(env, root, PROGRAM, name, job["backend"], str(job["trace"]))
        if proc.returncode or b"\n__CASE__" not in proc.stdout:
            raise ValueError(
                (name, job, proc.returncode, proc.stderr.decode(errors="replace")[-900:])
            )
        result = json.loads(proc.stdout.rsplit(b"\n__CASE__", 1)[1])
    return dict(
        job,
        name=name,
        task=item["id"],
        rev=rev,
        blob=digest(raw),
        tested=edited,
        probe=digest(PROGRAM.encode()),
        result=result,
    )


def main(env):
    with (ROOT / "results/replay.csv").open(encoding="utf-8") as f:
        items = {r["id"]: r for r in csv.DictReader(f)}
    repos = {name: p for name, p, _ in repositories(RAW)}
    docs = []
    observations = []
    for task, case in samples().items():
        repo = repos[task.rsplit("-", 1)[0].replace("__", "/")]
        item = items[task]
        docs.append(source(repo, item, case))
        for job in settings(case["name"]):
            out = trial(env, repo, item, case, job)
            observations.append(out)
            print(case["name"], job, out["result"], flush=True)
    lines(ROOT / "paper/intent-sources.jsonl", docs)
    target = ROOT / "paper/intent-cases.jsonl"
    if target.exists():
        for row, prior in zip(
            observations, map(json.loads, target.read_text().splitlines()), strict=True
        ):
            assert dict(row, result=categorical(row["result"])) == dict(
                prior, result=categorical(prior["result"])
            )
            if row != prior:
                print("Call totals varied", row["result"]["gcd"], prior["result"]["gcd"])
    else:
        lines(target, observations)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--environment", type=Path, required=True)
    main(p.parse_args().environment.resolve())
