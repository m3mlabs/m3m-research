"""Replay the fixture outside the project's pyproject configuration with a GC intervention."""

import argparse
from pathlib import Path

from .score import lines
from .stream_deferred import ROOT, program, run, trials

CHECK = r"""
import tempfile,gc,functools
assert Path(tempfile.gettempdir()).resolve()==Path.cwd().parent/"fixture"
cfg=black.find_pyproject_toml
assert cfg((str(root/"manual.py"),))==str(root/"pyproject.toml")
tmp=Path(black.dump_to_file("x=1"))
assert tmp.parent.resolve()==Path(tempfile.gettempdir()).resolve()
assert cfg((str(tmp),)) is None
resp["outside"]=True
def checks():
"""

INTERVENTION = r"""
    return tests
resp["original"]=checks()
calls={"format_file_in_place":0,"format_stdin_to_stdout":0}
def collect(fn):
    @functools.wraps(fn)
    def wrapper(*args,**kwargs):
        result=fn(*args,**kwargs)
        calls[fn.__name__]+=1
        gc.collect()
        return result
    return wrapper
for name in calls:setattr(black,name,collect(getattr(black,name)))
resp["collect"]=checks()
resp["calls"]=calls
print("\n__STREAM__"+json.dumps(resp,sort_keys=True))
"""


def probe():
    text = program()
    tests = text[
        text.index("from tests.test_black import BlackTestCase") : text.index('resp["tests"]=')
    ]
    return (
        text[: text.index("class Seen")]
        + CHECK
        + "\n".join("    " + r for r in tests.splitlines())
        + "\n"
        + INTERVENTION
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--envs", type=Path, required=True)
    root = p.parse_args().envs.resolve()
    for prefix in ("stream38", "stream"):
        result = []
        for k in trials():
            env = root / (prefix + ("-yes" if k["installed"] else "-no"))
            row = run(env, k, probe(), sibling=True)
            out = row["obs"]
            result.append(row)
            print(prefix, len(result), k, out["original"], out["collect"], out["calls"], flush=True)
        lines(ROOT / "paper" / (prefix + "-fixture.jsonl"), result)
