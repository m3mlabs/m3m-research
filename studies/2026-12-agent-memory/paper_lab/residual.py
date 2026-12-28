"""Instrument the interrupted helper, then compare the four expressions directly."""

import argparse
import ast
import io
import json
import subprocess
import tarfile
import tempfile
from pathlib import Path

from field_lab.history import git
from replay_lab.controls import restricted

from .adjudicate import CHECK
from .collect import write
from .effects import DEST, data
from .packets import tag
from .real import population, runtime
from .score import get, lines
from .stopped import ID, MODULE, TEST
from .survival import check_env
from .ticket_sites import fetch

FALLBACK = "checksol(u, u, eq, minimal=True)"
MODELS = {"opening": FALLBACK}
for unit, symbols in [("python", "True, False"), ("sympy", "S.true, S.false")]:
    for suffix, expr in [("cast", "bool(eq)"), ("keep", "eq")]:
        MODELS[unit + "_" + suffix] = f"{expr} if eq in ({symbols}) else {FALLBACK}"
FOCUS = TEST + "::test_substitution_with_infeasible_solution"
NOTE = """
        if __import__('builtins')._zero_count < 64:
            __import__('builtins')._zero_count += 1
            __import__('builtins')._zero_log(type(eq).__name__, eq is S.Zero, eq is S.One,
                                             type(satisfy).__name__, satisfy is False)"""
WATCH = """
import builtins
handle=open(".observed", "x")
def entry(*args):
    print(json.dumps(args),file=handle,flush=True)
builtins._zero_count=0
builtins._zero_log=entry
"""
SMALL = r"""
import importlib,sys,json,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(140,140))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
root=Path.cwd()
sys.path.insert(0,str(root))
import sympy
assert Path(sympy.__file__).resolve().is_relative_to(root)
from sympy import S, Eq, symbols, FiniteSet, sqrt
from sympy.solvers.solveset import nonlinsolve,substitution
facts=[]
for v in [S.Zero,S.One,S.false,S.true]:
    facts.append(dict(name=type(v).__name__,py=v in (True,False),sp=v in (S.true,S.false),
                      coerced=bool(v),identity=v is False))
x,y=symbols("x y")
out=[]
for how,fx in [("substitution",substitution),("nonlinsolve",nonlinsolve)]:
    for name,eqs,args,desired in [
        ("same",[x-1,x-1],[x],FiniteSet((1,))),
        ("scaled",[x-1,2*x-2],[x],FiniteSet((1,))),
        ("inconsistent",[x-1,x-2],[x],S.EmptySet),
        ("pair_same",[x-1,y-2,x-1],[x,y],FiniteSet((1,2))),
        ("pair_scaled",[x-1,y-2,2*x-2],[x,y],FiniteSet((1,2))),
        ("pair_inconsistent",[x-1,y-2,x-2],[x,y],S.EmptySet),
        ("root",[sqrt(x)-1,sqrt(x)-1],[x],FiniteSet((1,))),
        ("ticket",[Eq(1,x+y),Eq(1,-x+y-1),Eq(1,-x+y-1)],[x,y],FiniteSet((-S.Half,3*S.Half))),
    ]:
        record=dict(function=how,name=name)
        try:
            observed=fx(eqs,args)
            record.update(actual=str(observed)[:200],success=(observed==desired))
        except Exception as e:
            record.update(error=type(e).__name__,success=False)
        out.append(record)
print("\n__OUTCOME__"+json.dumps(dict(facts=facts,cases=out)))
"""


def normalized(code):
    return ast.dump(ast.parse(code), include_attributes=False)


def inputs(parent, item):
    base = git(item["mirror"], "show", item["meta"]["base"] + ":" + MODULE).decode()
    assert base.count("        satisfy = " + FALLBACK + "\n        if satisfy is False:") == 1
    prefix = "        satisfy = "
    bodies = {k: base.replace(prefix + FALLBACK, prefix + v, 1) for k, v in MODELS.items()}
    controls = {}
    for rec in data("ticket-repairs"):
        if rec["id"] == ID:
            body = fetch(parent, item, rec)[MODULE]
            hits = [k for k, r in bodies.items() if normalized(body) == normalized(r)]
            controls[rec["arm"]] = hits
    assert controls["archive"] == ["python_cast"] and controls["summary"] == ["sympy_cast"]
    assert "satisfy = eq if eq in (True, False)" in item["spec"]["patch"]
    return bodies, controls


def one(task, item, body, mode):
    venv, tree, module, paths = task
    with tempfile.TemporaryDirectory(prefix="residual-") as work:
        root = Path(work).resolve()
        with tarfile.open(fileobj=io.BytesIO(tree)) as tar:
            tar.extractall(root, filter="data")
        path = root / MODULE
        assert path.resolve() == path and path.is_file() and module == "sympy"
        git(
            root,
            "apply",
            "--no-index",
            "--whitespace=nowarn",
            "-",
            data=item["spec"]["test_patch"].encode(),
        )
        if mode == "python_keep":
            git(
                root,
                "apply",
                "--no-index",
                "--whitespace=nowarn",
                "-",
                data=item["spec"]["patch"].encode(),
            )
            assert normalized(path.read_text()) == normalized(body)
        observe = mode != "small"
        if observe:
            needle = "    def _append_eq("
            left, right = body.split(needle)
            split = right.index("\n        if satisfy is False:")
            body = left + needle + right[:split] + NOTE + right[split:]
        path.write_text(body)
        program = CHECK.replace("class Events:", WATCH + "\nclass Events:") if observe else SMALL
        try:
            p = restricted(venv.resolve(), root, program, module, FOCUS, timeout=200)
        except subprocess.TimeoutExpired:
            result = dict(error="timeout")
        else:
            if b"sandbox-exec:" in p.stderr:
                raise RuntimeError("Missing sandbox")
            if p.returncode:
                if p.returncode != -24:
                    raise RuntimeError(
                        "Unexpected exit " + str(p.returncode) + " " + str(p.stderr[-400:])
                    )
                result = dict(code=p.returncode)
            else:
                assert b"\n__OUTCOME__" in p.stdout
                result = json.loads(p.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
        if observe:
            log = root / ".observed"
            assert log.is_file() and log.resolve() == log and log.stat().st_size < 24000
            result["steps"] = [json.loads(s) for s in log.read_text().splitlines()]
        return result


def run(parent):
    check_env(parent)
    item = population()[ID]
    home = parent / "residual"
    home.mkdir(exist_ok=True)
    task = runtime(item, parent)
    bodies, controls = inputs(parent, item)
    print("Normalized equivalence", controls, flush=True)
    out = []
    for kind in ("trace", "small"):
        for n, order in enumerate((list(bodies), list(bodies)[::-1])):
            for key in order:
                filepath = home / f"{kind}-{n}-{key}.json"
                if not filepath.exists():
                    result = one(task, item, bodies[key], key if kind == "trace" else kind)
                    write(
                        filepath,
                        dict(mode=key, kind=kind, rep=n, body=tag(bodies[key]), output=result),
                    )
                r = get(filepath)
                assert (
                    r["mode"] == key
                    and r["body"] == tag(bodies[key])
                    and r["kind"] == kind
                    and r["rep"] == n
                )
                out.append(dict(**r, base=item["meta"]["base"], matches=controls, focus=FOCUS))
                print(kind, n, key, r["output"].get("code", "returned"), flush=True)
    lines(DEST / "residual.jsonl", out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, type=Path)
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(p.parse_args().root.resolve())
