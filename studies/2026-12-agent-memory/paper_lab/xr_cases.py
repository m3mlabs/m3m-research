"""Test the two xarray comments on the versions that depended on them."""

import argparse
import ast
import io
import json
import tarfile
import tempfile
import textwrap
from pathlib import Path

from field_lab.history import digest, git, show
from replay_lab.controls import restricted
from replay_lab.validate import EMBEDDED, normalized, safety
from review.citation_frame import PAPER

from .score import lines

MIRROR = Path(".cache/replay-v1/mirrors/pydata__xarray.git").resolve()
ALIGN = "xarray/core/alignment.py"
ZARR = "xarray/backends/zarr.py"
TESTS = "xarray/tests/test_dataset.py"
BOUNDARIES = {
    "before": "86fb71d8",
    "refactor": "dfdeef79",
    "opening": "3f295511",
    "repair": "4c05d384",
    "broken": "d933578e",
    "chunk": "10f2aa10",
    "both": "0c2d2b40",
    "modern": "7fdf7815",
    "tip": "9e82a108",
}
CHECK = b"if is_alignable(v) and k not in indexes:"
PLAIN = b"if is_alignable(v):"
CHUNK = b"store=self.zarr_group.chunk_store,"
STORE = b"store=self.zarr_group.store,"
BOTH = b"self.zarr_group.store if _zarr_v3() else self.zarr_group.chunk_store"

PROGRAM = r"""
import sys, resource, json
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(40,40))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
root=Path.cwd()
sys.path.insert(0, str(root))
import numpy as np, pandas as pd
import xarray as xr
assert Path(xr.__file__).resolve()==root/'xarray/__init__.py'
result=dict(python=sys.version.split()[0],numpy=np.__version__,pandas=pd.__version__)
mode,consolidated,fmt=sys.argv[1:]
def error(ex):
    frame=ex.__traceback__
    while frame.tb_next:
        frame=frame.tb_next
    code=frame.tb_frame.f_code
    return dict(error=type(ex).__name__,file=Path(code.co_filename).name,
                function=code.co_name,line=frame.tb_lineno)
if mode=="align":
    from xarray import Dataset,DataArray
    from xarray.testing import assert_identical
    for method in ('auto_align','dimension_override'):
        code=compile(Path(method+'.py').read_text(),method+'.py','exec')
        exec(code)
        try:
            globals()['test_setitem_'+method](None)
        except Exception as ex:
            result[method]=error(ex)
        else:
            result[method]='pass'
    for name,op in [('slice',lambda d:d['x'][:2]),('array',lambda d:np.array([0,1])),
                    ('coordinate',lambda d:[0,1])]:
        ds=xr.Dataset({'x':[0,1,2]})
        try:
            target=ds.coords if name=='coordinate' else ds
            target['x']=op(ds)
            result[name]=dict(length=ds.sizes['x'],values=["NaN" if np.isnan(v) else v for v in ds['x'].values.tolist()])
        except Exception as ex:
            result[name]=error(ex)
else:
    import zarr,numcodecs
    result.update(zarr=zarr.__version__,numcodecs=numcodecs.__version__)
    store=str(root/'on_disk.zarr')
    consolidated=bool(int(consolidated))
    kw=dict(zarr_format=int(fmt)) if mode=="modern" else {}
    def values(xs):
        return xr.Dataset({'a':('n',np.asarray(xs,dtype=np.int32))})
    stage='save'
    try:
        values([1,2,3,4]).to_zarr(store,mode='w',consolidated=True,**kw)
        stage='inspect'
        g=zarr.open_consolidated(store,mode='r+') if consolidated else zarr.open_group(store,mode='r+')
        result.update(store=type(g.store).__name__,
                      chunks=type(g.chunk_store).__name__ if hasattr(g,'chunk_store') else None,
                      initial=g['a'][:].tolist())
        stage='overwrite'
        values([8,9]).to_zarr(store,region={'n':slice(1,3)},consolidated=consolidated,
                              write_empty_chunks=False,**kw)
        stage='verify'
    except Exception as ex:
        result.update(error(ex))
    result.update(stage=stage)
    try:
        result.update(stored=zarr.open_group(store,mode='r')['a'][:].tolist())
    except Exception as ex:
        result.update(read=error(ex))
print('\n__XR__'+json.dumps(result,sort_keys=True,allow_nan=False))
"""


def tests(root):
    rev = BOUNDARIES["repair"]
    source = git(MIRROR, "cat-file", "blob", rev + ":" + TESTS).decode()
    (suite,) = [
        n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == "TestDataset"
    ]
    out = {}
    for name in ("auto_align", "dimension_override"):
        (node,) = [
            n
            for n in suite.body
            if isinstance(n, ast.FunctionDef) and n.name == "test_setitem_" + name
        ]
        assert not node.decorator_list
        fragment = "".join(source.splitlines(True)[node.lineno - 1 : node.end_lineno])
        assert not name == "auto_align" or all(
            fragment.encode() in git(MIRROR, "cat-file", "blob", r + ":" + TESTS)
            for r in list(BOUNDARIES.values())[:4]
        )
        (root / (name + ".py")).write_text(textwrap.dedent(fragment))
        out[name] = dict(start=node.lineno, end=node.end_lineno, sha=digest(fragment.encode()))
    return out


def extract(root, rev, mode):
    tree = safety(MIRROR, rev)
    assert tree == ("embedded" if mode == "modern" else "checked")
    # Only package files. Never import the repository's tests or harness configuration.
    raw = git(MIRROR, "archive", "--format=tar", rev, "--", "xarray", ":(exclude)xarray/tests")
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        index = set()
        for entry in tar.getmembers():
            parts = entry.name.split("/")
            assert parts[0] == "xarray" and not parts[1:2] == ["tests"]
            assert all(
                normalized(t) not in (".git", "..", ".", "") and t.encode() not in EMBEDDED
                for t in parts
            )
            assert (entry.isdir() or entry.isfile()) and normalized(entry.name) not in index
            index.add(normalized(entry.name))
        tar.extractall(root, filter="data")
    return dict(tree=tree, archive=digest(raw), entries=len(index))


def trial(folder, label, toggle, consolidated, fmt):
    env, mode = (
        ("fresh39", "align")
        if fmt == 0
        else ("xzarr2", "old")
        if label in ("broken", "chunk")
        else ("xzarr3", "modern")
    )
    rev = show(MIRROR, "rev-parse", BOUNDARIES[label])
    path = ALIGN if not fmt else ZARR
    with tempfile.TemporaryDirectory(prefix="xr-probe-") as d:
        root = Path(d).resolve()
        receipt = extract(root, rev, mode)
        if not fmt:
            receipt["methods"] = tests(root)
        file = root / path
        assert file.resolve() == file
        data = file.read_bytes()
        assert data == git(MIRROR, "cat-file", "blob", rev + ":" + path)
        if toggle:
            former, after = (
                (CHECK, PLAIN)
                if label in ("before", "repair")
                else (PLAIN, CHECK)
                if not fmt
                else (CHUNK, STORE)
                if label == "chunk"
                else (BOTH, b"self.zarr_group.chunk_store")
                if label == "both"
                else (STORE, CHUNK)
            )
            assert data.count(former) == 1
            file.write_bytes(data.replace(former, after))
        tested = digest(file.read_bytes())
        proc = restricted(
            (folder / env).resolve(), root, PROGRAM, mode, str(consolidated), str(fmt)
        )
        if proc.returncode or b"\n__XR__" not in proc.stdout:
            raise ValueError(
                (
                    label,
                    toggle,
                    consolidated,
                    fmt,
                    proc.returncode,
                    proc.stderr.decode(errors="replace")[-1600:],
                )
            )
        result = json.loads(proc.stdout.rsplit(b"\n__XR__", 1)[1])
    return dict(
        label=label,
        rev=rev,
        mode=mode,
        toggle=toggle,
        consolidated=consolidated,
        fmt=fmt,
        original=digest(data),
        tested=tested,
        probe=digest(PROGRAM.encode()),
        result=result,
        **receipt,
    )


def main(folder, smoke):
    receipts = []
    for repeat in range(1 if smoke else 2):
        for i, label in enumerate(BOUNDARIES):
            if smoke and i not in (1, 3, 4, 5, 6, 8):
                continue
            for toggle in range(1 if label == "broken" or smoke else 2):
                for fmt in [0] if i < 4 else [2] if i < 6 or smoke else [2, 3]:
                    for consolidated in [0] if not fmt else [1] if smoke else [1, 0]:
                        try:
                            obs = trial(folder, label, toggle, consolidated, fmt)
                        except (ValueError, AssertionError) as ex:
                            if smoke and isinstance(ex, ValueError):
                                print(ex, flush=True)
                                continue
                            raise
                        print(repeat, label, toggle, fmt, consolidated, obs["result"], flush=True)
                        receipts.append(dict(obs, repeat=repeat))
    if not smoke:
        target = PAPER / "xr-probes.jsonl"
        if target.exists():
            assert [json.loads(v) for v in target.read_text().splitlines()] == receipts
        else:
            lines(target, receipts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    main(args.root.resolve(), args.smoke)
