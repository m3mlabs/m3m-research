"""Trace the 2016 and 2019 regression tests on the same guard."""

import argparse
import ast
import json
import tempfile
import textwrap
from pathlib import Path

from field_lab.history import digest, git, show
from replay_lab.controls import restricted
from review.citation_frame import PAPER

from .score import lines
from .xr_cases import ALIGN, BOUNDARIES, CHECK, MIRROR, PLAIN, extract, tests

ARRAY = "xarray/tests/test_dataarray.py"
REVS = [
    "585b9a79",
    "28123bb9",
    "06244df5",
    "aabda43c",
    "cc5015aa",
    "5b727951",
    BOUNDARIES["before"],
    BOUNDARIES["refactor"],
    "4254b4af",
    BOUNDARIES["opening"],
    BOUNDARIES["repair"],
]

PROGRAM = r"""
import sys, resource, json
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(40,40))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
root=Path.cwd()
sys.path.insert(0,str(root))
line,tracing=map(int,sys.argv[1:])
def error(ex):
    tb=ex.__traceback__
    while tb.tb_next:
        tb=tb.tb_next
    code=tb.tb_frame.f_code
    return dict(error=type(ex).__name__,file=Path(code.co_filename).name,
                function=code.co_name,line=tb.tb_lineno)
result={}
try:
    import numpy as np, pandas as pd
    import xarray as xr
    from xarray import Dataset,DataArray
    from xarray.testing import assert_identical
    from xarray.core.alignment import deep_align
except Exception as ex:
    print('\n__XR__'+json.dumps(dict(unavailable=error(ex))))
    sys.exit(0)
assert Path(xr.__file__).resolve()==root/'xarray/__init__.py'
assert Path(deep_align.__code__.co_filename).resolve()==root/'xarray/core/alignment.py'
def count(frame,event,arg):
    if event=='line' and frame.f_lineno==line and frame.f_code is deep_align.__code__:
        variables=frame.f_locals
        v=variables['v']
        active=variables['k'] in variables['indexes']
        hits.append([bool(active),type(v).__name__,isinstance(v,(DataArray,Dataset))])
    return count
def workaround(_):
    arr=DataArray(range(3),dims=['abc'])
    new=DataArray([1,2,3],dims=['abc'],coords=[[1,2,3]])
    ds=arr.to_dataset(name="foo")
    ds["abc"]=new
    assert ds["abc"].values.tolist()==[1,2,3]
for case,method in [('original','test_coords_replacement_alignment'),('workaround','workaround'),
                    ('later','test_setitem_dimension_override')]:
    if case!='workaround':
        exec(compile(Path(case+'.py').read_text(),case+'.py','exec'))
    hits=[]
    if tracing:
        sys.settrace(count)
    try:
        globals()[method](None)
    except Exception as ex:
        res=error(ex)
    else:
        res='pass'
    finally:
        sys.settrace(None)
    result[case]=dict(result=res,hits=hits)
print('\n__XR__'+json.dumps(result,sort_keys=True))
"""


def legacy(rev, root):
    tests(root)
    (root / "dimension_override.py").rename(root / "later.py")

    def code(ver, path):
        raw = git(MIRROR, "cat-file", "blob", ver + ":" + path).decode()
        (node,) = [
            t
            for t in ast.walk(ast.parse(raw))
            if isinstance(t, ast.FunctionDef) and t.name == "test_coords_replacement_alignment"
        ]
        fragment = "".join(raw.splitlines(True)[node.lineno - 1 : node.end_lineno])
        assert not node.decorator_list
        return dict(
            path=path, start=node.lineno, end=node.end_lineno, sha=digest(fragment.encode())
        ), textwrap.dedent(fragment)

    test, body = code(BOUNDARIES["before"], ARRAY)
    (root / "original.py").write_text(body)
    names = git(MIRROR, "ls-tree", "-rz", "--name-only", rev, "--", "xarray").decode().split("\0")
    (path,) = [n for n in names if n in (ARRAY, ARRAY.replace("tests", "test"))]
    local, actual = code(rev, path)
    assert ast.dump(ast.parse(actual)) == ast.dump(ast.parse(body))
    return dict(prior=test, version=local)


def observe(env, ref, toggle, tracing):
    rev = show(MIRROR, "rev-parse", ref)
    with tempfile.TemporaryDirectory(prefix="xarray-path-") as td:
        root = Path(td).resolve()
        ctx = extract(root, rev, "align")
        ctx.update(legacy(rev, root))
        f = root / ALIGN
        raw = f.read_bytes()
        assert raw == git(MIRROR, "cat-file", "blob", rev + ":" + ALIGN)
        present = CHECK in raw
        orig, alt = (CHECK, PLAIN) if present else (PLAIN, CHECK)
        assert raw.count(orig) == 1
        line = raw[: raw.index(orig)].count(b"\n") + 1
        if toggle:
            f.write_bytes(raw.replace(orig, alt))
        result = restricted(env, root, PROGRAM, str(line), str(tracing))
        if result.returncode or b"\n__XR__" not in result.stdout:
            raise ValueError((ref, result.stderr.decode(errors="replace")[-750:]))
        outcome = json.loads(result.stdout.rsplit(b"\n__XR__", 1)[1])
        return dict(
            **ctx,
            head=rev,
            date=show(MIRROR, "log", "-1", "--format=%cs", rev),
            probe=digest(PROGRAM.encode()),
            original=digest(raw),
            tested=digest(f.read_bytes()),
            line=line,
            tracing=tracing,
            toggle=toggle,
            present=present,
            result=outcome,
        )


def main(env):
    observations = []
    for rep in (0, 1):
        for version in REVS:
            for toggle in (0, 1):
                for tracing in (0, 1):
                    r = observe(env, version, toggle, tracing)
                    print(rep, version, toggle, tracing, r["result"], flush=True)
                    observations.append(dict(r, repeat=rep))
    path = PAPER / "xr-path.jsonl"
    if path.exists():
        assert observations == list(map(json.loads, path.read_text().splitlines()))
    else:
        lines(path, observations)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--env", type=Path, required=True)
    main(p.parse_args().env.resolve())
