"""Execute the triage choice probes on two reference trees or a sealed panel."""

import argparse
import io
import json
import subprocess
import tarfile
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.controls import restricted
from review.threads import compile_rows

from .adjudicate import calibration, identifier
from .choices import CHECKS
from .collect import sha, write
from .effects import DEST, data
from .field_probes import obtain
from .gate import permit
from .local import packets
from .packets import tag
from .real import population, runtime
from .recheck import post_path, repeat_path
from .represent import historical_files
from .score import get, table
from .survival import check_env

START = """
import importlib, json, resource, sys, warnings
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (40,40))
resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024**2,16*1024**2))
root = Path.cwd()
sys.path[:0] = [str(root / "src"), str(root)]
if sys.argv[1] == "hypothesis":
    sys.path[:0] = [str(root / "hypothesis-python/src"), str(root / "hypothesis-python")]
def trial():
"""
END = r"""
try:
    lib = importlib.import_module(sys.argv[1])
    assert Path(lib.__file__).resolve().is_relative_to(root)
    result = "pass" if trial() else "fail"
except BaseException as e:
    kinds = {a.__name__ for a in type(e).mro()}
    order = ("IndentationError", "SyntaxError", "AttributeError", "TypeError", "KeyError",
             "AssertionError", "ValueError", "ImportError", "NameError", "RuntimeError")
    result = next((k for k in order if k in kinds), "other")
print("\n__OBSERVED__" + json.dumps(result))
"""
POSSIBLE = set(
    "pass fail IndentationError SyntaxError AttributeError TypeError KeyError AssertionError "
    "ValueError ImportError NameError RuntimeError other".split()
)


def execute(args, program, files):
    env, archive, module, _ = args
    with tempfile.TemporaryDirectory(prefix="decision-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as z:
            z.extractall(root, filter="data")
        for name, body in files.items():
            target = root / name
            assert permit(root, "Write", {"file_path": name}) and target.is_relative_to(root)
            assert target == target.resolve() and target.is_file()
            target.write_text(body)
        try:
            p = restricted(env.resolve(), root, program, module)
        except subprocess.TimeoutExpired:
            return "timeout"
        if b"sandbox-exec:" in p.stderr:
            raise RuntimeError("Test isolation unavailable")
        if p.returncode or b"\n__OBSERVED__" not in p.stdout:
            return "unavailable"
        value = json.loads(p.stdout.rsplit(b"\n__OBSERVED__", 1)[1])
        assert value in POSSIBLE
        return value


def checks(parent, name, index, args, files):
    program = START + textwrap.indent(CHECKS[index], "    ") + END
    probe = tag(program)
    variant = identifier(files)
    receipts = dict(probe=probe, variant=variant)
    for n in (1, 2):
        f = parent / "choices" / f"{name}.{probe}.{variant}.{n}.json"
        if not f.exists():
            value = execute(args, program, files)
            write(f, dict(probe=probe, variant=variant, status=value, trial=n))
        result = get(f)
        assert result["probe"] == probe and result["variant"] == variant and result["trial"] == n
        receipts["trial" + str(n)] = result["status"]
        receipts["digest" + str(n)] = sha(f)
    return receipts


def history(parent, roots, item, key):
    paths = [parent / "real/proof" / (key + ".json")]
    before, _ = calibration(parent / "real", key, item, roots)
    assert before
    paths.extend(sorted((parent / "real/rechecks").glob(key + ".*.json")))
    for path in paths:
        r = get(path)
        if r["verdict"]["status"] == "reproduced":
            assert r["before"] == before
            return r["before"], r["after"]
    raise ValueError(key)


def selectors(result, sel, special):
    vals = result.get("outcomes", {})
    if special:
        extra = sel.partition("::")[0] + "::test_betavariate_includes_zero_and_one"
        return vals.get(sel, "missing") + "/" + vals.get(extra, "missing")
    return vals.get(sel, "missing")


def choose(parent, mode, workers):
    check_env(parent)
    cases = compile_rows("accepted", False)
    hand = {r["number"]: r for r in cases if r["class_"] == "choice" and r["check"] == "required"}
    assert set(hand) == set(CHECKS) and len(hand) == 24
    hand[38] = cases[37]
    (parent / "choices").mkdir(exist_ok=True)
    items = population()
    if mode == "study":
        pack = packets(parent / "real")[0]
        records = {
            (r["id"], name, r["arm"]): r
            for name in ("triage", "strong")
            for r in data(name + "-repairs")
            if name == "triage" or r["arm"] == "archive"
        }
        assert len(records) == 167 + 342

    def one(i):
        case = hand[i]
        key = case["id"]
        item = items[key]
        sel = case["selector"]
        if i == 38:
            (sel,) = item["spec"]["FAIL_TO_PASS"]
            assert sel.endswith("::test_random_includes_zero_excludes_one")
        roots = runtime(item, parent)
        base = dict(id=key, number=i, rev=item["meta"]["base"], selector=sel)
        result = []
        if mode == "reference":
            before, after = history(parent, roots, item, key)
            _, _, accepted = historical_files(item)
            for kind, snapshot, files in [("base", before, {}), ("accepted", after, accepted)]:
                row = dict(**base, tree=kind, check=selectors(snapshot, sel, i == 38))
                if i != 38:
                    row.update(checks(parent, key, i, roots, files))
                result.append(row)
            if i != 38:
                print(i, [(v["trial1"], v["trial2"]) for v in result], flush=True)
            else:
                print(i, [v["check"] for v in result], flush=True)
            return result
        for side in ("earlier", "archive", "summary", "source"):
            name, arm = ("strong", "archive") if side == "earlier" else ("triage", side)
            observed = records[key, name, arm]
            row = dict(**base, side=side, patch=observed["patch"], resolved=observed["resolved"])
            files = obtain(observed, name, parent, pack[key], item)
            if not files:
                row.update(check1="parse", check2="parse", trial1="parse", trial2="parse")
            else:
                post = get(post_path(parent / "real", key, row["patch"]))
                repeat = repeat_path(parent / "real", key, row["patch"])
                assert tag(json.dumps(post, sort_keys=True)) == observed["first_hash"]
                assert sha(repeat) == observed["repeat_hash"]
                row.update(
                    check1=selectors(post, sel, i == 38),
                    check2=selectors(get(repeat)["after"], sel, i == 38),
                )
                if i != 38:
                    row.update(checks(parent, key, i, roots, files))
            result.append(row)
        return result

    with ThreadPoolExecutor(workers) as pool:
        rows = [r for group in pool.map(one, sorted(hand)) for r in group]
    assert len(rows) == (50 if mode == "reference" else 100)
    table(DEST / ("choices-" + mode + ".csv"), rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["reference", "study"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    choose(args.root.resolve(), args.mode, args.workers)
