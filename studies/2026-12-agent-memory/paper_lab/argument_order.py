"""Separate a convention about reversed arguments from a particular implementation."""

import argparse
import ast
import io
import json
import re
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from native_lab.evidence import hook_event
from replay_lab.controls import restricted

from .adjudicate import identifier, test
from .collect import write
from .effects import DEST, data, lines_of
from .handoff import previous
from .packets import tag
from .real import population, runtime
from .represent import historical_files
from .score import get, integrity, lines
from .selector_evidence import encode
from .survival import check_env, overlay
from .ticket_evidence import EDIT
from .ticket_prepare import REQUEST, THREAD
from .ticket_sites import ARMS, fetch

FIRST, SECOND = "sympy__sympy-21662", "sympy__sympy-23372"
V = "sympy/physics/vector/"
FILES = [V + p + ".py" for p in ("frame", "vector", "tests/test_frame", "tests/test_vector")]
WORDS = dict(
    exception="VectorTypeError",
    definition="def _check_frame(other):",
    call="_check_frame(frame)",
    raise_frame="raise VectorTypeError(other, ReferenceFrame('A'))",
    old_check="raises(VectorTypeError, lambda: _check_frame(0))",
    swap="axis, angle = angle, axis",
    old_swap="A.orient_axis(B, 1, -B.x)",
    new_test="def test_issue_23366():",
)
PROBE = r"""
import warnings,sys,resource,json
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(140,140))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
root=Path.cwd()
sys.path.insert(0,str(root))
import sympy
assert Path(sympy.__file__).resolve().is_relative_to(root)
from sympy.physics.vector import ReferenceFrame, dynamicsymbols
from sympy.physics.vector.frame import _check_frame
def axis(sym=False,rev=False,invalid=False):
    A=ReferenceFrame('A')
    N=ReferenceFrame('N')
    v,a = (N.x+N.y+N.z,dynamicsymbols('theta')) if sym else (-N.x,1)
    if invalid:
        v=1
    if rev:
        v,a=a,v
    A.orient_axis(N,v,a)
    if invalid:
        return False
    if sym:
        B=ReferenceFrame('B')
        B.orient_axis(N,N.x+N.y+N.z,dynamicsymbols('theta'))
        return B.dcm(N)==A.dcm(N)
    return A.dcm(N)==sympy.Matrix([[1,0,0],[0,sympy.cos(1),-sympy.sin(1)],[0,sympy.sin(1),sympy.cos(1)]])
def diff(rev=False):
    u=dynamicsymbols('u')
    N=ReferenceFrame('N')
    args=(N,u) if rev else (u,N)
    return (u*N.x).diff(*args)==N.x
out={}
for key,f in dict(normal=axis,swapped=lambda:axis(rev=True),
                  symbolic=lambda:axis(True),symbolic_rev=lambda:axis(True,True),
                  invalid=lambda:axis(invalid=True),derivative=diff,
                  reverse=lambda:diff(True),helper=lambda:_check_frame(0)).items():
    result={}
    with warnings.catch_warnings(record=True) as log:
        warnings.simplefilter('always')
        try:
            result.update(value=bool(f()))
        except Exception as e:
            result.update(error=type(e).__name__,type_error=isinstance(e,TypeError))
        result.update(warnings=[w.category.__name__ for w in log])
    out[key]=result
print("\n__OUTCOME__"+json.dumps(out))
"""


def hits(s):
    compact = re.sub(r"\s", "", s)
    return [k for k, v in WORDS.items() if re.sub(r"\s", "", v) in compact]


def inputs(item):
    rev = item["meta"]["base"]
    result = {}
    for path in FILES:
        body = git(item["mirror"], "show", rev + ":" + path).decode()
        found = {k: [] for k in WORDS}
        for i, line in enumerate(body.splitlines(), 1):
            for p in hits(line):
                found[p].append(i)
        result[path] = dict(digest=tag(body), hits={k: v for k, v in found.items() if v})
    return result


def receipt(root, k, row):
    arm = row["arm"]
    folder = previous(root / "tickets" / k / arm)
    cert = integrity(folder)
    assert cert["hashes"]["session.json"] == row["session"]
    event = get(folder / "session.json")
    limit = min(
        turn["t"]
        for turn in event["trace"]
        if turn["kind"] == "response"
        for b in turn["visible"]
        if b["type"] == "tool_use" and b["name"] in EDIT
    )
    returns = []
    for h in sorted(event["hooks"], key=lambda v: v["t"]):
        if h["event"] not in ("SessionStart", "PostToolUse", "PostToolUseFailure"):
            continue
        block = hook_event(dict(h, tool_name=h.get("tool_name", "SessionStart")))
        observations = {}
        for field in ("hook", "result", "action"):
            text = block[field] or ""
            observations[field] = dict(digest=tag(text), found=hits(text))
        returns.append(
            dict(
                tool=block["tool"],
                early=h["t"] < limit,
                truncated=block["truncated"],
                failed=h["event"] == "PostToolUseFailure",
                **observations,
            )
        )
    ready = root / "tickets-ready" / k / "repo"
    supplied = next(r for r in lines_of("tickets") if r["id"] == k)
    sources = dict(
        issue=(ready / REQUEST).read_bytes().decode(),
        discussion=(ready / THREAD).read_bytes().decode(),
        note=get(root / "real" / "triage" / (k + ".author.json"))["note"],
    )
    assert all(tag(value) == supplied[key] for key, value in sources.items())
    return dict(
        id=k,
        arm=arm,
        session=row["session"],
        events=returns,
        inputs={key: hits(v) for key, v in sources.items()},
    )


def replace(body, old, new):
    assert body.count(old) == 1
    return body.replace(old, new)


def decision(body, endpoint):
    method = next(
        d
        for c in ast.parse(body).body
        if isinstance(c, ast.ClassDef)
        for d in c.body
        if isinstance(d, ast.FunctionDef) and d.name == endpoint
    )
    digits = [d for d in method.body if isinstance(d, ast.If)]
    target = next(x for x in digits if isinstance(x.body[0], (ast.Raise, ast.Assign)))
    return target


def variations(k, sub):
    if k == FIRST:

        def branch(body):
            v = decision(body, "orient_axis")
            assert len(v.body) == 1 and not v.orelse and "Vector" in ast.unparse(v.test)
            return ast.get_source_segment(body, v.body[0])

        swap = branch(sub["archive"])
        error = branch(sub["summary"])
        assert swap == "axis, angle = angle, axis" and error.startswith("raise TypeError")
        for arm in ARMS:
            before = branch(sub[arm])
            assert before == swap or before.startswith("raise TypeError")
            yield arm, replace(sub[arm], before, error if arm == "archive" else swap)
    else:
        base = sub["archive"]
        q = decision(base, "diff")
        verb = ast.get_source_segment(base, q)
        assert verb.startswith("if isinstance(var, ReferenceFrame):")
        start = "        " + verb + "\n"
        ins = "        _check_frame(frame)\n        var = sympify(var)"
        dep = "from sympy.physics.vector.frame import _check_frame"
        yield "archive", replace(base, start, "")
        for arm in ("summary", "source"):
            yield arm, replace(replace(sub[arm], ins, start + ins), dep, dep + ", ReferenceFrame")
        yield (
            "transport",
            replace(base, ast.get_source_segment(base, q.body[0]), "var, frame = frame, var"),
        )


def construct(parent, k, item):
    _, opening, integrated = historical_files(item)
    (path,) = opening
    assert path == FILES[int(k == SECOND)]
    rows = {r["arm"]: r for r in data("ticket-repairs") if r["id"] == k}
    edits = {arm: fetch(parent, item, rows[arm]) for arm in ARMS}
    assert all(set(d) == {path} for d in edits.values())
    variants = dict(opening=opening, integrated=integrated, **edits)
    for arm, file in variations(k, {a: x[path] for a, x in edits.items()}):
        name = arm if arm == "transport" else arm + "_changed"
        variants[name] = {path: file}
    plan = dict(
        id=k,
        base=item["meta"]["base"],
        site=path,
        source=inputs(item),
        patch=tag(item["spec"]["patch"]),
        fixture=tag(item["spec"]["test_patch"]),
        forms={
            a: dict(digest=identifier(x), parsed=tag(ast.dump(ast.parse(x[path]))))
            for a, x in variants.items()
        },
        probe=tag(PROBE),
    )
    return plan, variants, rows


def probe(task, item, changes):
    venv, tree, module, paths = task
    assert module == "sympy"
    with tempfile.TemporaryDirectory(prefix="sym-vector-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(tree)) as stream:
            stream.extractall(root, filter="data")
        overlay(root, changes, set(paths) | set(item["meta"]["test_paths"]))
        try:
            p = restricted(venv.resolve(), root, PROBE, module, timeout=200)
        except subprocess.TimeoutExpired:
            return dict(error="timeout")
        if b"sandbox-exec:" in p.stderr:
            raise RuntimeError("Missing sandbox")
        if p.returncode or b"\n__OUTCOME__" not in p.stdout:
            return dict(error="exit", code=p.returncode)
        return json.loads(p.stdout.rsplit(b"\n__OUTCOME__", 1)[1])


def work(parent, mode):
    all_items = population()
    cases = {k: construct(parent, k, all_items[k]) for k in (FIRST, SECOND)}
    plan = [x[0] for x in cases.values()]
    if mode == "plan":
        lines(DEST / "order-plan.jsonl", plan)
        return
    assert plan == lines_of("order-plan")
    out = []
    views = []
    check_env(parent)
    for k, (config, variations, rows) in cases.items():
        item = all_items[k]
        task = runtime(item, parent)
        home = parent / "argument-order" / k
        home.mkdir(parents=True, exist_ok=True)
        ref = next(r for r in lines_of("test-evidence") if r["id"] == k)
        names = set(item["spec"]["FAIL_TO_PASS"]) | set(item["spec"]["PASS_TO_PASS"])

        def trial(job):
            label, kind, i = job
            files = variations[label]
            path = home / f"{label}.{kind}.{i}.json"
            fixed = dict(id=k, arm=label, kind=kind, trial=i, setup=identifier(config))
            if not path.exists():
                assert mode == "run"
                case = (
                    test(task, item, complete_files=files)
                    if kind == "test"
                    else probe(task, item, files)
                )
                write(path, dict(**fixed, result=case))
            r = get(path)
            result = r.pop("result")
            assert fixed == r
            return dict(**r, result=result)

        jobs = [
            (label, kind, i)
            for i in (1, 2)
            for label in (list(variations) if i == 1 else reversed(variations))
            for kind in (["probe", "test"] if i == 1 else ["test", "probe"])
        ]
        with ThreadPoolExecutor(2) as pool:
            seq = []
            for n, r in enumerate(pool.map(trial, jobs), 1):
                seq.append(r)
                print(k, n, "of", len(jobs), flush=True)
        for rec in seq:
            if rec["kind"] == "test":
                names.update(rec["result"].get("outcomes", {}))
        index = {tag(k + "\0" + s): s for s in names}
        assert sorted(index) == ref["names"]
        for rec in seq:
            if rec["kind"] == "test":
                rec["result"] = encode([index[h] for h in ref["names"]], rec["result"])
        out.extend(seq)
        views.extend(receipt(parent, k, rows[arm]) for arm in ARMS)
    lines(DEST / "order-trials.jsonl", out)
    lines(DEST / "order-returns.jsonl", views)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["plan", "run", "check"])
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    work(a.root.resolve(), a.mode)
