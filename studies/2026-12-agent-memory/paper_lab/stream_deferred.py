"""An explicit collection boundary, the time of stream destruction and a long sequence."""

import argparse
from pathlib import Path

from .design import ROOT
from .score import lines
from .stream_cases import PROBE, run, trials

EXTRA = r"""
import gc,weakref
assert gc.isenabled()
from tests.test_black import read_data
text,_=read_data("expression.py")
def parse_fixture():
    import ast
    try: ast.parse(text)
    except SyntaxError as e: return dict(status="syntax",line=e.lineno)
    return dict(status="valid")
resp["fixture"]=parse_fixture()

def many():
    gc.collect()
    buf=io.BytesIO()
    orig=sys.stdout
    sys.stdout=io.TextIOWrapper(buf,write_through=True)
    opts=dict(fast=False,mode=black.FileMode(),write_back=black.WriteBack.DIFF)
    try:
        for i in range(1,129):
            p=Path("diff"+str(i)+".py")
            p.write_bytes(f"x={i}\n".encode())
            outcome=attempt(lambda:black.format_file_in_place(p,**opts))
            if outcome!="ok":return dict(success=i-1,next=outcome)
        return dict(success=128,next=None)
    finally: sys.stdout=orig
resp["many"]=many()
gc.disable()
gc.collect()
controlled=[]
for wait in (False,True):
    for m in modes:
        for s in ("file","stdin"):
            for i in (False,True):
                gc.collect()
                controlled.append(control(m,s,i,wait))
resp["boundary"]=controlled
def plain(with_proxy,action):
    gc.collect()
    buf=io.BytesIO()
    f=io.TextIOWrapper(buf,write_through=True)
    ref=weakref.ref(f)
    if with_proxy:
        wrapped=wrap_stream(f,convert=None,strip=False,autoreset=False,wrap=True)
        assert wrapped is f and hasattr(wrapped,"detach")
        del wrapped
    if action=="real":
        assert f.detach() is buf
    elif action=="noop":
        f.detach=lambda:None
        f.detach()
    del f
    a=dict(proxy=with_proxy,method=action,alive=ref() is not None,closed=buf.closed)
    gc.collect()
    a.update(after=ref() is not None,final=buf.closed)
    return a
resp["life"]=[plain(p,x) for p in ([False,True] if resp["wrapped"] else [False])
             for x in ("real","noop","untouched")]
gc.enable()
"""


def program():
    # Reuse both original calls verbatim for the natural comparison. A second
    # copy of run() makes the placement of the GC intervention inspectable.
    original = PROBE.replace(
        "Path(black.__file__).resolve().is_relative_to(root)",
        "root in Path(black.__file__).resolve().parents",
    )
    second = original[original.index("def run(") : original.index("modes=[")]
    second = second.replace(
        "def run(mode,source,observe):", "def control(mode,source,observe,wait):"
    )
    second = second.replace(
        '        r["second"]=',
        """        r["wait"]=wait
        if not wait:gc.collect()
        r["between"]=buf.closed
        r["second"]=""",
    )
    second = second.replace(
        '        r["write"]=',
        """        r["last"]=buf.closed
        gc.collect()
        r["final"]=buf.closed
        r["write"]=""",
    )
    assert 'r["last"]' in second and 'r["between"]' in second
    return (
        original[: original.index('print("\\n__STREAM__"')]
        + second
        + EXTRA
        + original[original.index('print("\\n__STREAM__"') :]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--envs", required=True, type=Path)
    root = parser.parse_args().envs.resolve()
    probe = program()
    for prefix in ("stream38", "stream"):
        results = []
        for k in trials():
            env = root / (prefix + ("-yes" if k["installed"] else "-no"))
            row = run(env, k, probe)
            results.append(row)
            print(
                prefix,
                len(results),
                k,
                row["obs"]["fixture"],
                row["obs"]["many"],
                row["obs"]["tests"],
                flush=True,
            )
        lines(ROOT / "paper" / (prefix + "-boundary.jsonl"), results)
