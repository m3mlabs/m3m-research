"""Post hoc process trace for the real historical two-edit example in omissions.md."""

import argparse
import io
import json
import tarfile
import tempfile
from pathlib import Path

from replay_lab.controls import restricted

from .design import ROOT
from .real import population, runtime
from .represent import historical_files
from .score import lines
from .survival import check_env

KEY = "sympy__sympy-26027"
A = "sympy/core/function.py"
B = "sympy/functions/combinatorial/numbers.py"
CODE = """
from pathlib import Path
import json,sys,resource
resource.setrlimit(resource.RLIMIT_CPU,(60,60))
sys.path.insert(0,str(Path.cwd()))
import sympy
assert Path(sympy.__file__).resolve().is_relative_to(Path.cwd())
from sympy import fibonacci,limit,GoldenRatio,oo,Symbol
from sympy.core.function import Function
goal=Function._eval_as_leading_term.__code__
calls=[]
def observe(f,event,out):
    if f.f_code is goal and event=='return':
        v=f.f_locals['self']
        if v.func is fibonacci:
            calls.append((v,f.f_locals.get('args'),out))
n=Symbol('n',integer=True,positive=True)
expr=fibonacci(n+1)/fibonacci(n)
if sys.argv[1]=='trace':
    sys.setprofile(observe)
answer=limit(expr,n,oo)
sys.setprofile(None)
print(json.dumps(dict(input=str(expr),result=str(answer),ok=answer==GoldenRatio,
    calls=[[str(y)for y in z]for z in calls])))
"""


def measure(env, tree, files, trace):
    with tempfile.TemporaryDirectory(prefix="fib-trace-") as tmp:
        root = Path(tmp).resolve()
        with tarfile.open(fileobj=io.BytesIO(tree)) as t:
            t.extractall(root, filter="data")
        for path, code in files.items():
            assert path in (A, B) and (root / path).resolve() == root / path
            (root / path).write_text(code)
        r = restricted(env.resolve(), root, CODE, "trace" if trace else "plain", timeout=72)
        if r.returncode:
            raise RuntimeError((r.returncode, r.stderr[-380:]))
        return json.loads(r.stdout)


def main(root):
    check_env(root)
    item = population()[KEY]
    _, old, new = historical_files(item)
    assert set(new) == {A, B}
    env, tree, *_ = runtime(item, root)
    rows = []
    for use_a, use_b in ((0, 0), (0, 1), (1, 0), (1, 1)):
        sources = {A: (old, new)[use_a][A], B: (old, new)[use_b][B]}
        for repeat in (0, 1):
            for trace in (0, 1):
                result = measure(env, tree, sources, trace)
                if trace and not repeat:
                    print(use_a, use_b, str(result)[:390])
                rows.append(
                    dict(
                        id=KEY,
                        base=item["meta"]["base"],
                        trial=repeat,
                        keep_expression=use_a,
                        rewrite=use_b,
                        trace=trace,
                        **result,
                    )
                )
    lines(ROOT / "paper/fibonacci.jsonl", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    main(p.parse_args().envs.resolve())
