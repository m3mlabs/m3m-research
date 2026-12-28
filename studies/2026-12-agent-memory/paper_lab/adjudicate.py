"""Replay submitted edits in restricted copies of pre-opening repositories."""

import argparse
import io
import json
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from replay_lab.controls import RUN, judge, preflight, restricted

from .collect import write
from .local import packets
from .packets import ARMS, tag
from .real import envs, population, runtime
from .repair import apply, parse

# More room for a CPU-intensive test than the screening pipeline allowed. No
# wall-clock feedback, test selectors or grader paths reach the repair model.
CHECK = RUN.replace("(40,40)", "(140,140)")
DIAGNOSTIC = (
    CHECK.replace("record={}", "record={}\nlocations={}")
    .replace(
        "record[report.nodeid]=status",
        """record[report.nodeid]=status
            if status=='failed':
                c=getattr(report.longrepr,'reprcrash',None)
                if c is not None:
                    locations[report.nodeid]=[Path(c.path).name,c.lineno,c.message[:280]]""",
    )
    .replace("outcomes=record", "outcomes=record,locations=locations")
)


def test(args, item, changes=None, reference=False, *, complete_files=None, explain=False):
    venv, tree, module, files = args
    with tempfile.TemporaryDirectory(prefix="code-repair-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(tree)) as stream:
            stream.extractall(root, filter="data")
        for patch in [item["spec"]["test_patch"]] + ([item["spec"]["patch"]] if reference else []):
            git(root, "apply", "--no-index", "--whitespace=nowarn", "-", data=patch.encode())
        for name, edits in (changes or {}).items():
            target = root / name
            if not (
                target.is_file() and target.resolve() == target and target.is_relative_to(root)
            ):
                raise ValueError("Unsafe edit")
            if (
                name in files
                or name in item["meta"]["test_paths"]
                or name not in item["meta"]["paths"]
            ):
                raise ValueError("Invalid edit target")
            old = target.read_text()
            original = git(item["mirror"], "show", item["meta"]["base"] + ":" + name).decode()
            if old.splitlines() != original.splitlines():
                raise ValueError("Evaluator overwrote code")
            target.write_text(apply(old, edits))
        for name, body in (complete_files or {}).items():
            from .gate import permit

            target = root / name
            if (
                Path(name).is_absolute()
                or not permit(root, "Write", dict(file_path=name))
                or target.resolve() != target
            ):
                raise ValueError("Unexpected file path")
            if name in files or name in item["meta"]["test_paths"] or len(body) > 4 * 1024**2:
                raise ValueError("Invalid patch contents")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body)
        try:
            program = DIAGNOSTIC if explain else CHECK
            p = restricted(venv.resolve(), root, program, module, *files, timeout=200)
        except subprocess.TimeoutExpired:
            return dict(error="timeout")
        if b"sandbox-exec:" in p.stderr:
            raise RuntimeError("Sandbox unavailable")
        if p.returncode or b"\n__OUTCOME__" not in p.stdout:
            typical = [
                e
                for e in (
                    "SyntaxError",
                    "IndentationError",
                    "ModuleNotFoundError",
                    "ImportError",
                    "AttributeError",
                    "NameError",
                    "TypeError",
                )
                if e.encode() in p.stderr
            ]
            return dict(error=typical[-1] if typical else "exit", code=p.returncode)
        result = json.loads(p.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
        if result["exit"] not in (0, 1):
            return dict(error="collection", exit=result["exit"])
        return result


def calibration(directory, key, item, args):
    path = directory / "proof" / (key + ".json")
    rows = [json.loads(path.read_text())]
    if rows[0]["verdict"]["status"] != "reproduced":
        for i in range(2):
            dest = directory / "rechecks" / f"{key}.{i}.json"
            if not dest.exists():
                before = test(args, item)
                after = test(args, item, reference=True)
                trial = dict(before=before, after=after, verdict=judge(item["spec"], before, after))
                write(dest, trial)
            rows.append(json.loads(dest.read_text()))
    outcomes = [v["verdict"]["status"] for v in rows]
    proved = [r for r in rows if r["verdict"]["status"] == "reproduced"]
    return (proved[0]["before"] if proved else None), outcomes


def identifier(edits):
    return tag(json.dumps(edits, sort_keys=True, separators=(",", ":")))


def grade_one(items, packets, directory, envroot, key, variant="readers", design=None):
    result = (
        directory / ("scores" if variant == "readers" else variant + "-scores") / (key + ".json")
    )
    if result.exists():
        return
    rows = []
    item = items[key]
    packet = packets[key]
    if design is None:
        design = [(i, arm) for i in range(2 if variant == "readers" else 1) for arm in ARMS]
    files = [directory / variant / (key + f".{i}.{arm}.json") for i, arm in design]
    assert files and len(files) == len(set(files))
    if not all(p.exists() for p in files):
        return
    args = runtime(item, envroot)
    before, controls = calibration(directory, key, item, args)
    seen = {}
    for p in files:
        obj = json.loads(p.read_text())
        info = dict(
            arm=obj["arm"], copy=obj["copy"], seed=obj["seed"], response=tag(obj["visible"])
        )
        try:
            blocks = parse(obj["visible"], packet["allowed"])
        except ValueError as err:
            rows.append(dict(info, status="parse", error=str(err), resolved=False))
            continue
        signature = identifier(blocks)
        if signature not in seen:
            dest = directory / "checks" / (key + "." + signature + ".json")
            post = json.loads(dest.read_text()) if dest.exists() else test(args, item, blocks)
            if before is not None:
                decision = judge(item["spec"], before, post)
            else:
                decision = {"status": "control"}
            if "error" in post:
                decision["error"] = post["error"]
                if post.get("code") is not None:
                    decision["code"] = post["code"]
            verdict = dict(**decision, resolved=decision["status"] == "reproduced", patch=signature)
            seen[signature] = verdict
            if not dest.exists():
                write(dest, post)
        rows.append(dict(info, **seen[signature]))
    write(result, dict(id=key, calibration=controls, scores=rows))
    return key


def run(directory, envroot, workers, variant="readers", design=None):
    for (label, version), venv in envs(envroot).items():
        expected = "7.4.4" if (label, version) == ("fresh", "3.9.25") else "8.3.3"
        if preflight(venv.resolve(), expected) != version:
            raise ValueError("Runtime mismatch")
    destination = "scores" if variant == "readers" else variant + "-scores"
    for sub in (destination, "checks", "rechecks"):
        (directory / sub).mkdir(exist_ok=True)
    items = population()
    packs, order = packets(directory)
    keys = [row["id"] for row in order if row["copy"] == 1]
    if design is not None:
        assert set(design) <= set(keys)
        keys = [k for k in keys if k in design]

    def one(key):
        return grade_one(items, packs, directory, envroot, key, variant, design and design[key])

    with ThreadPoolExecutor(workers) as pool:
        for i, key in enumerate(pool.map(one, keys)):
            if key is not None:
                print(i + 1, key, flush=True)
    print("Complete jobs", len(list((directory / destination).glob("*.json"))), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--direct", action="store_const", const="direct", dest="variant")
    mode.add_argument("--strong", action="store_const", const="strong", dest="variant")
    p.set_defaults(variant="readers")
    args = p.parse_args()
    run(args.out.resolve(), args.envs.resolve(), args.workers, args.variant)
