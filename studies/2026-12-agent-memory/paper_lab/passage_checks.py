"""Run six preselected checks on disposable copies under a local process sandbox."""

import argparse
import ast
import io
import json
import tarfile
import tempfile
from pathlib import Path

from field_lab.history import digest, git, show
from replay_lab.controls import restricted
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety

from .effects import DEST, lines_of
from .score import lines

SOURCES = {
    108: "src/attr/_funcs.py",
    134: "sympy/core/expr.py",
    160: "sympy/simplify/sqrtdenest.py",
    169: "sympy/physics/vector/frame.py",
    178: "sympy/combinatorics/subsets.py",
    193: "sympy/solvers/solvers.py",
}
TESTS = {
    169: ("landing", "sympy/physics/vector/tests/test_frame.py", [(501, 533)]),
    178: ("base", "sympy/combinatorics/tests/test_subsets.py", [(6, 12)]),
    193: (
        "base",
        "sympy/solvers/tests/test_solvers.py",
        [(1748, 1748), (1750, 1751), (1977, 1977)],
    ),
}
INPUTS = {
    108: dict(x=1, y=2, new=7),
    134: [
        "x",
        "y",
        "x * y",
        "x - y",
        "1 - x - y",
        "1 - x + y",
        "x/y",
        "(x + x*y) / y",
        "x * (x + x**3)",
        "3*x",
        "x**2",
        "sqrt(2)",
        "1/x",
        "1/(x-y)",
    ],
    160: ["I", "4 + I", "sqrt(-2 + 2*I*sqrt(3))", "1 + I*sqrt(3)"],
    169: ["A", "B", "C", "D"],
    178: [["a", "a"], ["b", "b"], ["b", "bc"], ["a", "ab"], ["a", "a"]],
    193: ["5**(x/2) - 2**(3/x)", "sin(x) + tan(x)", "3*x - 6"],
}
PROGRAM = r"""
import ast, json, os, resource, sys, warnings
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(40,40))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
root=Path.cwd()
os.environ["SYMPY_GROUND_TYPES"]="python"
sys.path[:0]=[str(root/'src'),str(root)]
q=int(sys.argv[1])
params=json.loads(sys.argv[2])
out={}
info=dict(python='.'.join(map(str,sys.version_info[:3])))
assert info["python"]=="3.9.25"
if q==108:
    import attr as pkg
else:
    import sympy as pkg,mpmath
    from sympy import I, Matrix, cos, log, pi, sin, solve, sqrt, symbols, tan, ZZ
    assert type(ZZ(1)) is int
    info.update(mpmath=mpmath.__version__,integer=type(ZZ(1)).__name__)
    assert info["mpmath"]=="1.3.0"
    x,y=symbols('x y')
assert Path(pkg.__file__).resolve().is_relative_to(root)
# attrs obtains this attribute from installed distribution metadata. Only the
# archived source tree is present here. Identify that tree by Git revision.
info["package"]=pkg.__name__
def exercise(f):
    try:
        return f()
    except Exception as error:
        return type(error).__name__
def run(text,env):
    exec(compile(text,"historical.py","exec"),env)
    return "pass"
samples=[p.read_text() for p in sorted(root.glob("selected-*.txt"))]
if q==108:
    @pkg.s
    class Example:
        x=pkg.ib()
        y=pkg.ib(init=False,default=params["y"])
    obj=Example(params["x"])
    for f in [pkg.assoc,pkg.evolve]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            answer=exercise(lambda:f(obj,y=params["new"]))
        out[f.__name__]=dict(result=answer if isinstance(answer,str) else [answer.x,answer.y],
             distinct=answer is not obj if isinstance(answer,Example) else None,
             warnings=[dict(category=r.category.__name__,removal="will be removed" in str(r.message)) for r in caught])
    out["original"]=[obj.x,obj.y]
    out["doc_denies_removal"]="will not be removed" in (pkg.assoc.__doc__ or "")
elif q==134:
    for name in params:
        v=eval(name,dict(__builtins__={},x=x,y=y,sqrt=sqrt))
        row={}
        for k,e in [("positive",v),("negative",-v)]:
            value=exercise(lambda:e.extract_multiplicatively(-1))
            result=exercise(lambda:bool(e.could_extract_minus_sign()))
            row[k]=dict(extract=str(value),equal=bool(value == -e),choice=result)
        out[name]=row
elif q==160:
    from sympy.simplify.sqrtdenest import sqrt_depth,sqrtdenest,_sqrt_match
    ns=dict(__builtins__={},I=I,sqrt=sqrt)
    unit,total,e,expected=[eval(name,ns) for name in params]
    out.update(depth=[int(sqrt_depth(a)) for a in [unit,total,e]],match=str(_sqrt_match(e.base)))
    result=exercise(lambda:sqrtdenest(e))
    out["result"]=str(result)
    if not isinstance(result,str):
        out.update(square=bool(pkg.expand(result**2-e.base)==0),principal=bool(pkg.expand(result-expected)==0),
                   opposite=bool(pkg.expand(result+expected)==0),untouched=bool(result==e))
elif q==169:
    from sympy.physics.vector import ReferenceFrame
    F=[ReferenceFrame(n) for n in params]
    A,B,C,D=F
    for prev,nxt,angle in zip(F,F[1:],symbols("a b c")):
        nxt.orient_axis(prev,prev.x,angle)
    def report():
        return dict(direct=[str(d) for d in D._dcm_dict],cached=[str(d) for d in D._dcm_cache],
                    path=[str(d) for d in D._dict_list(A,0)])
    out["oriented"]=report()
    old=D.dcm(A)
    out["queried"]=report()
    direct=D._dcm_dict[C]*C._dcm_dict[B]*B._dcm_dict[A]
    out["product_matches"]=bool(direct==old)
    for frame in F:
        frame._dcm_dict.update(frame._dcm_cache)
    out["collapsed"]=report()
    out["value_matches"]=bool(D.dcm(A)==old)
    # Fresh frames in the test, independent of the simulated collapse.
    env=dict(ReferenceFrame=ReferenceFrame,symbols=symbols,Matrix=Matrix,sin=sin,cos=cos)
    out["later_test"]=exercise(lambda:run(samples[0]+"\ntest_dcm_cache_dict()\n",env))
elif q==178:
    from sympy.combinatorics.subsets import Subset
    objs=[Subset(list(a),list(b)) for a,b in params]
    out["eq"]=[bool(objs[0]==o) for o in objs[1:]]
    out["neq"]=[bool(objs[0]!=o) for o in objs[1:]]
    source=ast.parse(samples[0])
    assert len(source.body)==7
    recorded=dict(Subset=Subset)
    exec(compile(ast.Module([source.body[0]],[]),"subset","exec"),recorded)
    tests=[]
    for statement in source.body[1:]:
        assert isinstance(statement,ast.Assert) and isinstance(statement.test.ops[0],ast.Eq)
        def value(node):
            return eval(compile(ast.Expression(node),"subset","eval"),recorded)
        left=value(statement.test.left)
        right=value(statement.test.comparators[0])
        wrong=Subset([],list("abcd"))
        assert left.subset!=wrong.subset
        tests.append([bool(left==right),bool(left.subset==right.subset),bool(left==wrong)])
    out["examples"]=tests
elif q==193:
    env=dict(symbols=symbols,solve=solve,log=log,sqrt=sqrt,sin=sin,tan=tan,pi=pi)
    for pos,(sample,extra) in enumerate([(samples[0]+samples[1],{}),(samples[2],dict(x=x))]):
        target=ast.parse(sample).body[-1]
        assert isinstance(target,ast.Assert)
        assert ast.dump(target.test.left.args[0])==ast.dump(ast.parse(params[pos],mode="eval").body)
        out["test"+str(pos+1)]=exercise(lambda:run(sample,dict(env,**extra)))
    out["control"]=exercise(lambda:bool(solve(eval(params[2],dict(__builtins__={},x=x)))==[2]))
else:
    raise ValueError(q)
print("\n__RESULT__"+json.dumps(dict(info=info,out=out),sort_keys=True))
"""


def selection(repo, item, n):
    if n not in TESTS:
        return [], None
    stage, name, spans = TESTS[n]
    head = item[stage]
    original = git(repo, "cat-file", "blob", head + ":" + name)
    pieces = []
    for a, b in spans:
        block = original.splitlines(keepends=True)[a - 1 : b]
        assert len(block) == b - a + 1
        space = min(len(line) - len(line.lstrip()) for line in block if line.strip())
        text = b"".join(line[space:] if line.strip() else line for line in block)
        ast.parse(text)
        pieces.append(text)
    return pieces, dict(
        head=head,
        name=name,
        source=digest(original),
        spans=[list(v) for v in spans],
        samples=[digest(t) for t in pieces],
    )


def change(n, raw):
    parts = raw.splitlines(keepends=True)
    if n == 134:
        assert b"c = sympify(c)" in parts[1942] and b"if self is S.NaN:" in parts[1943]
        parts.insert(1943, b"        if c == -1:\n            return -self\n")
    elif n == 160:
        assert parts[36].strip() == b"if p.is_Atom:"
        parts.insert(36, b"    if p is S.ImaginaryUnit:\n        return 1\n")
    elif n == 193:
        assert [v.strip() for v in parts[2749:2752]] == [
            b"rewrite = lhs.rewrite(exp)",
            b"if rewrite != lhs:",
            b"return _vsolve(rewrite - rhs, sym, **flags)",
        ]
        del parts[2749:2752]
    else:
        raise ValueError(n)
    return b"".join(parts)


def run(env, repo, trial, n, mode):
    head = trial["landing" if mode == "landing" else "base"]
    assert safety(repo, head) == "checked"
    src = SOURCES[n]
    raw = git(repo, "cat-file", "blob", head + ":" + src)
    tested = change(n, raw) if mode == "intervention" else raw
    data = git(repo, "archive", "--format=tar", head)
    args = json.dumps(INPUTS[n], sort_keys=True, separators=(",", ":"))
    snippets, reference = selection(repo, trial, n)
    check = []
    for repeat in range(2):
        with tempfile.TemporaryDirectory(prefix="reference-check-") as folder:
            root = Path(folder).resolve()
            with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                tar.extractall(root, filter="data")
            target = root / src
            assert target.resolve() == target and target.read_bytes() == raw
            if tested != raw:
                target.write_bytes(tested)
            for j, body in enumerate(snippets):
                with (root / f"selected-{j}.txt").open("xb") as f:
                    f.write(body)
            p = restricted(env, root, PROGRAM, str(n), args)
            if p.returncode or b"\n__RESULT__" not in p.stdout:
                raise RuntimeError(
                    (n, mode, p.returncode, p.stderr.decode(errors="replace")[-1600:])
                )
            result = json.loads(p.stdout.rsplit(b"\n__RESULT__", 1)[1])
            check.append(dict(repeat=repeat + 1, result=result, stdout=digest(p.stdout)))
    assert check[0]["result"] == check[1]["result"]
    return dict(
        question=n,
        repo=trial["project"],
        assignment=trial["task"],
        cutoff=trial["cut"],
        version=mode,
        head=head,
        tree=show(repo, "rev-parse", head + "^{tree}"),
        file=src,
        base_hash=digest(raw),
        edited_hash=digest(tested),
        script=digest(PROGRAM.encode()),
        input_hash=digest(args.encode()),
        tests=reference,
        checks=check,
    )


def jobs():
    for n in SOURCES:
        yield n, "base"
        if n in (134, 160, 193):
            yield n, "intervention"
        if n in (108, 160, 169, 178):
            yield n, "landing"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--venv", type=Path, required=True)
    opt = p.parse_args()
    if not __debug__:
        raise SystemExit("Checks must be enabled")
    cases = {r["number"]: r for r in lines_of("before-question")}
    mirrors = {k: v for k, v, _ in repositories(RAW)}
    out = []
    for n, stage in jobs():
        src = cases[n]
        entry = run(opt.venv.resolve(), mirrors[src["project"]], src, n, stage)
        out.append(entry)
        print(n, stage, entry["checks"][0]["result"], flush=True)
    lines(DEST / "passage-checks.jsonl", out)
