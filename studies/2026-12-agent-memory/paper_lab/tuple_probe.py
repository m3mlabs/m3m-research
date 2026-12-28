"""Compare Hypothesis 3237's text requirement to the syntax of the printed line."""

import argparse
import difflib
import io
import json
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from replay_lab.controls import restricted

from .adjudicate import CHECK, identifier
from .collect import write
from .effects import DEST, data, lines_of
from .field_probes import obtain
from .packets import tag
from .real import population, runtime
from .repair import apply, parse
from .represent import historical_files
from .score import get, lines
from .selector_evidence import ALL, encode
from .survival import change, check_env, files_at, overlay
from .ticket_sites import fetch

ID = "hypothesisworks__hypothesis-3237"
EXACT = '    assert assignment_line == "(v1,) = state.populate_bundle()"'
PROBE = r"""
    import builtins
    builtins._check_printed(assignment_line)
"""
SAME = "    assert builtins._same_parsed(assignment_line)"
PREP = r"""
import ast, hashlib,builtins
captured=[]
def same(s):
    try:
        return ast.dump(ast.parse(s))==ast.dump(ast.parse("(v1,) = state.populate_bundle()"))
    except (SyntaxError,ValueError):
        return False
def mark(s):
    captured.append(dict(digest=hashlib.sha256(s.encode()).hexdigest(), same=same(s)))
builtins._check_printed=mark
builtins._same_parsed=same
"""
RUN = CHECK.replace("class Events:", PREP + "\nclass Events:").replace(
    "outcomes=record", "outcomes=record,printed=captured"
)
DEMO = r"""
import sys,json,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(140,140))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
root=Path.cwd()
sys.path[:0]=[str(root/"hypothesis-python/src"),str(root/"hypothesis-python")]
import hypothesis
assert Path(hypothesis.__file__).resolve().is_relative_to(root)
from hypothesis.stateful import multiple
def fail_if_42(x):
    assert x!=42
out={}
for mode in ("plain","comma","tuple"):
    try:
        value=multiple(42)
        if mode=="plain":
            v1=value
        elif mode=="comma":
            v1, = value
        else:
            (v1,) = value
        try:
            fail_if_42(v1)
            failed=False
        except AssertionError:
            failed=True
        out[mode]=dict(kind=type(v1).__name__,integer=(type(v1) is int and v1==42),failed=failed)
    except Exception as e:
        out[mode]=dict(error=type(e).__name__)
print("\n__OUTCOME__"+json.dumps(out))
"""


def assignments(parent, item, inspect=False):
    requests = []
    work = {}

    def record(panel, arm, i, patch, files):
        sig = identifier(files) if files or panel == "opening" else ""
        requests.append(dict(panel=panel, arm=arm, copy=i, patch=patch, variant=sig))
        if not sig:
            return
        assert work.setdefault(sig, files) == files
        if inspect:
            print(panel, arm, i, sig[:8])
            for path, body in files.items():
                old = git(item["mirror"], "show", item["meta"]["base"] + ":" + path).decode()
                print(
                    "\n".join(
                        s
                        for s in difflib.unified_diff(old.splitlines(), body.splitlines(), n=1)
                        if s.startswith(("+", "-"))
                    )
                )

    record("opening", "", 0, "", {})
    record("integrated", "", 0, tag(item["spec"]["patch"]), historical_files(item)[-1])
    pack = get(parent / "real" / "packets" / (ID + ".json"))
    for panel in ALL:
        for r in data(panel + "-repairs"):
            if r["id"] != ID:
                continue
            arm = r["arm"]
            i = int(r.get("copy", 0))
            if not r["patch"]:
                assert r["status"] == "parse"
                files = {}
            elif panel == "ticket":
                files = fetch(parent, item, r)
            elif panel == "replication":
                raw = get(parent / "real" / panel / f"{ID}.{i}.{arm}.json")["visible"]
                assert tag(raw) == r["response"]
                edits = parse(raw, pack["allowed"])
                assert identifier(edits) == r["patch"]
                files = {
                    p: apply(
                        git(item["mirror"], "show", item["meta"]["base"] + ":" + p).decode(), values
                    )
                    for p, values in edits.items()
                }
            else:
                assert not r.get("reuse")
                files = obtain(r, panel, parent, pack, item)
            record(panel, arm, i, r["patch"], files)
    return requests, work


def one(args, item, files, case, method):
    venv, tree, module, paths = args
    assert module == "hypothesis"
    with tempfile.TemporaryDirectory(prefix="tuple-") as path:
        root = Path(path).resolve()
        with tarfile.open(fileobj=io.BytesIO(tree)) as stream:
            stream.extractall(root, filter="data")
        assert change(root, item["spec"]["test_patch"], False)
        (test,) = files_at(root, [case["selector"]])
        assert test in paths
        body = (root / test).read_text()
        assert (
            tag(body) == case["fixture"]
            and body.splitlines()[247] == EXACT
            and body.count(EXACT) == 1
        )
        overlay(root, files, set(paths) | set(item["meta"]["test_paths"]))
        if method != "demo":
            altered = PROBE + (EXACT if method == "exact" else SAME)
            (root / test).write_text(body.replace(EXACT, altered))
        program = DEMO if method == "demo" else RUN
        try:
            p = restricted(venv.resolve(), root, program, module, *paths, timeout=200)
        except subprocess.TimeoutExpired:
            return dict(error="timeout")
        if b"sandbox-exec:" in p.stderr:
            raise RuntimeError("Missing sandbox")
        if p.returncode or b"\n__OUTCOME__" not in p.stdout:
            return dict(error="exit", code=p.returncode)
        obs = json.loads(p.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
        if method != "demo" and obs["exit"] not in (0, 1):
            return dict(error="collection", code=obs["exit"])
        return obs


def main(parent, mode):
    item = population()[ID]
    requests, work = assignments(parent, item, mode == "inspect")
    case = next(x for x in lines_of("specification-traces") if x["id"] == ID)
    assert case["number"] == 153
    plan = dict(
        id=ID,
        assignments=requests,
        fixture=case["fixture"],
        programs=[tag(c) for c in [PROBE, EXACT, SAME, RUN, DEMO]],
    )
    print(len(requests), "placements including controls", len(work), "distinct", flush=True)
    if mode == "inspect":
        return
    if mode == "plan":
        lines(DEST / "tuple-plan.jsonl", [plan])
        return
    assert lines_of("tuple-plan") == [plan]
    home = parent / "tuple"
    home.mkdir(exist_ok=True)
    task = runtime(item, parent)
    check_env(parent)

    def trial(job):
        k, method, i = job
        path = home / f"{k}.{method}.{i}.json"
        fixed = dict(variant=k, method=method, trial=i, setup=identifier(plan))
        if not path.exists():
            assert mode == "run"
            result = one(task, item, work[k], case, method)
            write(path, dict(**fixed, outcome=result))
        r = get(path)
        out = r.pop("outcome")
        assert fixed == r
        return dict(**r, result=out)

    jobs = [
        (k, method, i)
        for i in [1, 2]
        for k in sorted(work, reverse=i == 2)
        for method in (["demo", "exact", "syntax"] if i == 1 else ["syntax", "exact", "demo"])
    ]
    evidence = []
    with ThreadPoolExecutor(2) as pool:
        for j, r in enumerate(pool.map(trial, jobs), 1):
            evidence.append(r)
            if not j % 6:
                print(j, "of", len(jobs), flush=True)
    tests = next(r for r in lines_of("test-evidence") if r["id"] == ID)
    raw = set(item["spec"]["FAIL_TO_PASS"]) | set(item["spec"]["PASS_TO_PASS"])
    for r in evidence:
        raw.update(r["result"].get("outcomes", {}))
    names = {tag(ID + "\0" + s): s for s in raw}
    assert sorted(names) == tests["names"]
    for r in evidence:
        if r["method"] == "demo":
            continue
        out = r.pop("result")
        r["printed"] = out.pop("printed", [])
        r["result"] = encode([names[s] for s in tests["names"]], out)
    lines(DEST / "tuple-trials.jsonl", evidence)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["plan", "inspect", "run", "check"])
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(a.root.resolve(), a.mode)
