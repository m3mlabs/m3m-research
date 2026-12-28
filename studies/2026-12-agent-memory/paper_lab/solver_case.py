"""Post hoc mechanism check for the sole applicable reversal that did not fail T."""

import argparse
import io
import json
import tarfile
import tempfile
from pathlib import Path

from field_lab.history import git
from replay_lab.controls import restricted

from .effects import DEST, data
from .real import envs, population
from .score import table
from .survival import bundle, change

CASE = "sympy__sympy-21602"
REWRITE = "2b9364ab5fe8353c7b2ee69b4438a7fd54652aee"
TRACE = r"""
import sys, os, json, resource
resource.setrlimit(resource.RLIMIT_CPU,(25,25))
resource.setrlimit(resource.RLIMIT_FSIZE,(2**20,2**20))
sys.path.insert(0,os.getcwd())
from sympy import Eq, symbols, nonlinsolve, FiniteSet, S
x,y=symbols("x y")
expect=FiniteSet((-S.Half, 3*S.Half))
record=dict(polynomial=0,substitution=0,append=0,correct=0,exception="")
def on_call(frame,event,arg):
    if event=="call" and frame.f_code.co_filename.endswith("/solvers/solveset.py"):
        for name,key in (("_handle_poly","polynomial"),("substitution","substitution"),("_append_eq","append")):
            if frame.f_code.co_name==name:
                record[key]+=1
sys.setprofile(on_call)
try:
    record["correct"]=int(nonlinsolve([Eq(1,x+y),Eq(1,-x+y-1),Eq(1,-x+y-1)],x,y)==expect)
except Exception as e:
    record["exception"]=type(e).__name__
finally:
    sys.setprofile(None)
print(json.dumps(record))
"""


def probe(venv, item, rev, undo):
    content = bundle(item["mirror"], rev)
    assert content
    with tempfile.TemporaryDirectory() as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(content)) as src:
            src.extractall(root, filter="data")
        if undo:
            assert change(root, item["spec"]["patch"], True)
        result = restricted(venv.resolve(), root, TRACE)
        if result.returncode:
            raise ValueError(result.stderr[-350:])
        return json.loads(result.stdout)


def main(folder):
    report = [
        r
        for r in data("survival")
        if r["point"] == "later" and r["eligible"] == "1" and r["protected"] == "0"
    ]
    assert [r["id"] for r in report] == [CASE]
    focus = report[0]
    item = population()[CASE]
    venv = envs(folder)[item["environment"]]
    repo = item["mirror"]
    parent = git(repo, "rev-parse", REWRITE + "^").decode().strip()
    revisions = [focus["landing"], parent, REWRITE, focus["checkout"]]
    records = []
    for rev, stage in zip(revisions, ["landing", "parent", "rewrite", "later"], strict=True):
        test = git(repo, "show", rev + ":sympy/solvers/tests/test_solveset.py")
        assert b"Eq(1, -x + y - 1), Eq(1, -x + y - 1)" in test
        for undo in (False, True):
            body = probe(venv, item, rev, undo)
            assert probe(venv, item, rev, undo) == body
            records.append(dict(rev=rev, stage=stage, reversed=int(undo), **body))
            print(stage, undo, body, flush=True)
    table(DEST / "solver-case.csv", records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    main(p.parse_args().envs.resolve())
