"""Trace the optional-index transition with the original test and one setup change."""

import argparse
import ast
import json
import re
import subprocess
import tempfile
import textwrap
from pathlib import Path
from unittest.mock import patch

from field_lab.history import digest, git, show
from replay_lab.controls import profile, restricted
from review.citation_frame import PAPER

from .collect import write
from .score import lines
from .xr_cases import ALIGN, CHECK, MIRROR, PLAIN, extract
from .xr_path import ARRAY, REVS

STAGES = ["1615a0f6", "7084df0e", *REVS]
OLD = "xarray/test/test_dataarray.py"
MERGE = "xarray/core/merge.py"
OAH = '\n(allow file-read* file-map-executable (subpath "/Library/Apple/usr/libexec/oah"))\n'

PROGRAM = r"""
from pathlib import Path
import sys, json, resource, os
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
resource.setrlimit(resource.RLIMIT_CPU,(100,100))
root=Path.cwd()
line,trace,early=map(int,sys.argv[1:])
sys.path.insert(0,str(root))
def error(ex):
    tb=ex.__traceback__
    path=[]
    while tb:
        path.append([Path(tb.tb_frame.f_code.co_filename).name,tb.tb_frame.f_code.co_name,tb.tb_lineno])
        tb=tb.tb_next
    return dict(error=type(ex).__name__,where=path[-3:])
import numpy as np,pandas as pd
out=dict(python=sys.version.split()[0],numpy=np.__version__,pandas=pd.__version__,machine=os.uname().machine)
try:
    import xarray as xr
    from xarray import Dataset,DataArray
    assert Path(xr.__file__).resolve()==root/'xarray/__init__.py'
    if early:
        from xarray.core.merge import _align_for_merge as target
        from xarray.test import TestCase
        instance=TestCase()
    else:
        from xarray.core.alignment import deep_align as target
        from xarray.testing import assert_identical
        instance=None
except Exception as ex:
    out['unavailable']=error(ex)
    print('\n__INDEX__'+json.dumps(out))
    sys.exit(0)
out['function']=target.__name__
def count(frame,event,arg):
    if frame.f_code is target.__code__ and event=='line' and frame.f_lineno==line:
        d=frame.f_locals
        hits.append([d['k'] in d['indexes'],isinstance(d['v'],DataArray)])
    return count
exec(compile(Path('original.py').read_text(),'original.py','exec'))
def clean(a):
    return ['NaN' if np.isnan(x) else x for x in a.values.tolist()]
for label in ('exact','array','explicit','converted','both','slice'):
    hits=[]
    result={}
    if trace:
        sys.settrace(count)
    try:
        if label=='exact':
            test_coords_replacement_alignment(instance)
        elif label=='slice':
            ds=Dataset({'x':[0,1,2]})
            ds['x']=ds['x'][:2]
            result['after']=clean(ds['x'])
        else:
            args={'coords':[[0,1,2]]} if label in ('explicit','both') else {}
            obj=DataArray([0,1,2],dims=['abc'],**args)
            other=DataArray([1,2,3],dims=['abc'],coords=[[1,2,3]])
            if label in ('converted','both'):
                obj=obj.to_dataset(name='foo')
            result['indexed']='abc' in obj.indexes
            obj['abc']=other
            result['after']=clean(obj['abc'])
    except Exception as ex:
        result.update(error(ex))
    finally:
        sys.settrace(None)
    result.update(hits=hits)
    out[label]=result
print('\n__INDEX__'+json.dumps(out,allow_nan=False))
"""


def original(root, rev):
    names = git(MIRROR, "ls-tree", "-rz", "--name-only", rev, "--", "xarray").decode().split("\0")
    (path,) = [n for n in names if n in (ARRAY, OLD)]
    raw = git(MIRROR, "cat-file", "blob", rev + ":" + path).decode()
    (t,) = [
        n
        for n in ast.walk(ast.parse(raw))
        if isinstance(n, ast.FunctionDef) and n.name == "test_coords_replacement_alignment"
    ]
    assert not t.decorator_list
    fragment = "".join(raw.splitlines(True)[t.lineno - 1 : t.end_lineno])
    (root / "original.py").write_text(textwrap.dedent(fragment))
    return dict(path=path, start=t.lineno, end=t.end_lineno, sha=digest(fragment.encode()))


def vintage(env, root, *args):
    base = (env / "bin/python").resolve().parents[4]
    assert (base / "Python.framework/Versions/3.6/Python").is_file()
    # macOS normally resolves Python.framework under /Library. Scope its search
    # to this unpacked PSF distribution after sandbox-exec enters the sandbox.
    spec = profile(env, root) + OAH + '(allow process-exec (literal "/usr/bin/env"))\n'
    return subprocess.run(
        [
            "/usr/bin/sandbox-exec",
            "-p",
            spec,
            "/usr/bin/env",
            "DYLD_FRAMEWORK_PATH=" + str(base),
            env / "bin/python",
            "-I",
            "-B",
            "-c",
            PROGRAM,
            *args,
        ],
        cwd=root,
        env=dict(
            HOME=str(root),
            TMPDIR=str(root),
            PATH="/usr/bin:/bin",
            OPENBLAS_NUM_THREADS="1",
            LANG="en_US.UTF-8",
            LC_ALL="en_US.UTF-8",
        ),
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=150,
    )


def observe(env, tag, toggle, tracing, older=False):
    rev = show(MIRROR, "rev-parse", tag)
    early = tag in STAGES[:2]
    src = MERGE if early else ALIGN
    with tempfile.TemporaryDirectory(prefix="xr-interpreter-") as d:
        root = Path(d).resolve()
        ctx = extract(root, rev, "align")
        ctx["test"] = original(root, rev)
        if early:
            setup = git(MIRROR, "cat-file", "blob", rev + ":setup.py")
            assert re.search(rb"MAJOR = 0\nMINOR = 8\nMICRO = 2\nISRELEASED = False", setup)
            f = root / "xarray/version.py"
            assert not f.exists()
            f.write_text("version = '0.8.2.dev'\nshort_version = '0.8.2'\n")
            ctx.update(build=digest(f.read_bytes()))
        f = root / src
        raw = f.read_bytes()
        assert raw == git(MIRROR, "cat-file", "blob", rev + ":" + src)
        present = CHECK in raw
        a, b = (CHECK, PLAIN) if present else (PLAIN, CHECK)
        assert raw.count(a) == 1
        n = raw[: raw.index(a)].count(b"\n") + 1
        if toggle:
            f.write_bytes(raw.replace(a, b))
        # Read-only access to the translation runtime on this Apple Silicon host.
        if older:
            p = vintage(env, root, str(n), str(tracing), str(int(early)))
        else:
            with patch("replay_lab.controls.profile", return_value=profile(env, root) + OAH):
                p = restricted(
                    env, root, PROGRAM, str(n), str(tracing), str(int(early)), timeout=150
                )
        if p.returncode or b"\n__INDEX__" not in p.stdout:
            raise ValueError((tag, p.returncode, p.stderr.decode(errors="replace")[-1200:]))
        result = json.loads(p.stdout.rsplit(b"\n__INDEX__", 1)[1])
        return dict(
            ctx,
            date=show(MIRROR, "log", "-1", "--format=%cs", rev),
            head=rev,
            src=src,
            parent=show(MIRROR, "rev-parse", rev + "^"),
            raw=digest(raw),
            tested=digest(f.read_bytes()),
            line=n,
            present=present,
            toggle=toggle,
            tracing=tracing,
            result=result,
            probe=digest(PROGRAM.encode()),
        )


def main(env, stash, older=False, provisioned=False):
    assert not provisioned or older
    stash.mkdir(parents=True, exist_ok=True)
    output = []
    for rep in (0, 1):
        for tag in STAGES[:2] if older else STAGES:
            for toggle in (0, 1):
                for tracing in (0, 1):
                    path = stash / f"{tag}.{toggle}.{tracing}.{rep}.json"
                    if not path.exists():
                        r = observe(env, tag, toggle, tracing, older)
                        print(rep, tag, toggle, tracing, r["result"], flush=True)
                        write(path, dict(r, repeat=rep))
                    record = json.loads(path.read_text())
                    assert record["probe"] == digest(PROGRAM.encode())
                    output.append(record)
    dest = PAPER / ("index-early.jsonl" if older else "index-tests.jsonl")
    if provisioned:
        dest = PAPER / "index-loaded.jsonl"
    if dest.exists():
        assert output == list(map(json.loads, dest.read_text().splitlines()))
    else:
        lines(dest, output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--env", type=Path, required=True)
    p.add_argument("--stash", type=Path, required=True)
    p.add_argument("--older", action="store_true")
    p.add_argument("--provisioned", action="store_true")
    a = p.parse_args()
    main(a.env.resolve(), a.stash.resolve(), a.older, a.provisioned)
