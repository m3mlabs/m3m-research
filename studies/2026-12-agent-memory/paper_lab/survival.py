"""Ask whether a later codebase still has an executable witness to an older fix."""

import argparse
import io
import json
import re
import subprocess
import tarfile
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from field_lab.history import ENV, git
from replay_lab.controls import PACKAGES, preflight, restricted
from replay_lab.fresh import MODULES
from replay_lab.validate import safety

from .adjudicate import CHECK
from .collect import write
from .design import ROOT
from .gate import permit
from .real import envs, population
from .score import get, lines, table

EXACT = CHECK.replace(
    "class Events:",
    """selected=set(json.loads(sys.argv.pop(2)))
class Events:
    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, items):
        items[:] = [item for item in items if item.nodeid in selected]""",
).replace("'--tb=no'", "'--tb=no','--continue-on-collection-errors'")
assert "items[:]" in EXACT and "continue-on-collection-errors" in EXACT


def check_env(folder):
    for (label, version), venv in envs(folder).items():
        expected = "7.4.4" if (label, version) == ("fresh", "3.9.25") else "8.3.3"
        assert preflight(venv.resolve(), expected) == version


def eligible(prior, now):
    return (
        prior["repo"] == now["repo"]
        and prior["id"] != now["id"]
        and prior["available"] < now["created"]
        and prior["end"] <= now["start"]
    )


def schedule(items):
    for key in sorted(items):
        source = items[key]["meta"]
        candidates = [v["meta"] for v in items.values() if eligible(source, v["meta"])]
        if candidates:
            latest = max(candidates, key=lambda x: (x["created"], x["id"]))
            git(
                items[key]["mirror"],
                "merge-base",
                "--is-ancestor",
                source["landing"],
                latest["base"],
            )
            yield dict(
                id=key,
                project=source["repo"],
                reader=latest["id"],
                landing=source["landing"],
                checkout=latest["base"],
                days=(latest["created"] - source["available"]) / 86400,
                intervening=latest["start"] - source["end"],
            )


@lru_cache(maxsize=3)
def bundle(repo, rev):
    if safety(repo, rev) != "checked":
        return None
    return git(repo, "archive", "--format=tar", rev)


def files_at(root, names):
    found = []
    for s in names:
        name, sep, _ = s.partition("::")
        if not sep or not re.fullmatch(r"[\w][\w./-]*\.py", name) or ".." in name.split("/"):
            raise ValueError("Invalid test selector")
        path = root / name
        if path.resolve() != path:
            raise ValueError("Test path mismatch")
        if path.is_file():
            found.append(name)
    return sorted(set(found))


def change(root, patch, reverse):
    args = ["git", "apply", "--no-index", "--whitespace=nowarn"]
    if reverse:
        args.append("--reverse")
    result = subprocess.run(
        args + ["-"], cwd=root, env=ENV, input=patch.encode(), capture_output=True, timeout=60
    )
    if not result.returncode:
        return True
    if (
        b"patch does not apply" in result.stderr
        or b"No such file" in result.stderr
        or (b"already exists" in result.stderr)
    ):
        return False
    raise RuntimeError(result.stderr[:200])


def overlay(root, changes, tests):
    for name, body in changes.items():
        file = root / name
        if (
            Path(name).is_absolute()
            or not permit(root, "Write", dict(file_path=name))
            or file.resolve() != file
            or name in tests
            or len(body) > 4 * 1024**2
        ):
            raise ValueError("Invalid change")
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(body)


def run(envroot, item, rev, selected, *, patch=None, reverse=False, changes=None):
    raw = bundle(item["mirror"], rev)
    if raw is None:
        return dict(status="unsafe")
    venv = envs(envroot)[item["environment"]]
    module = (PACKAGES | MODULES)[item["meta"]["repo"]]
    with tempfile.TemporaryDirectory(prefix="survive-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(raw)) as stream:
            stream.extractall(root, filter="data")
        tests = files_at(root, selected)
        if patch is not None and not change(root, patch, reverse):
            return dict(status="patch_conflict")
        if changes:
            overlay(root, changes, tests)
        if not tests:
            return dict(status="no_file")
        try:
            p = restricted(
                venv.resolve(),
                root,
                EXACT,
                module,
                json.dumps(sorted(selected)),
                *tests,
                timeout=205,
            )
        except subprocess.TimeoutExpired:
            return dict(status="timeout")
        if b"sandbox-exec:" in p.stderr:
            raise RuntimeError("Sandbox unavailable")
        if p.returncode or b"\n__OUTCOME__" not in p.stdout:
            return dict(status="exit", code=p.returncode)
        result = json.loads(p.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
        if not result["outcomes"].keys() <= set(selected):
            raise ValueError("Test selection changed")
        return dict(status="ran" if result["exit"] in (0, 1) else "collection", **result)


def labels(state, expected):
    return {k for k, v in state.get("outcomes", {}).items() if v == expected}


def counts(selected, raw):
    positive = []
    flipped = []
    for record in raw:
        live = labels(record["source"], "passed")
        failed = labels(record["revert"], "failed")
        positive.append(live)
        flipped.append(live & failed)
    once = positive[0]
    evaluated = once & (labels(raw[0]["revert"], "passed") | labels(raw[0]["revert"], "failed"))
    protected = set.intersection(*flipped) if len(raw) == 2 else set()
    return dict(
        scheduled=len(selected),
        collected=len(raw[0]["source"].get("outcomes", {})),
        pass_any=int(bool(once)),
        pass_all=int(len(once) == len(selected)),
        passing=len(once),
        eligible=int(bool(evaluated)),
        reversed=int(raw[0]["revert"]["status"] not in ("patch_conflict", "unsafe")),
        source_status=raw[0]["source"]["status"],
        revert_status=raw[0]["revert"]["status"],
        initial_hit=int(bool(flipped[0])),
        protected=int(bool(protected)),
        n_triggered=len(protected),
    )


def attempt(item, rev, spec, folder, dest):
    selected = spec["FAIL_TO_PASS"]
    if not dest.is_file():
        observations = []
        for i in range(2):
            source = run(folder, item, rev, selected)
            revert = run(folder, item, rev, selected, patch=spec["patch"], reverse=True)
            observations.append(dict(source=source, revert=revert))
            if not (labels(source, "passed") & labels(revert, "failed")):
                break
        write(dest, dict(rev=rev, selected=selected, results=observations))
    output = get(dest)
    assert output["rev"] == rev and selected == output["selected"]
    return counts(selected, output["results"]), output


def summarize(items, envroot, out, workers, limit):
    jobs = list(schedule(items))
    assert len(jobs) == 159
    lines(ROOT / "paper/test-schedule.jsonl", jobs)
    out.mkdir(parents=True, exist_ok=True)

    def one(job):
        key = job["id"]
        now = items[job["reader"]]
        past = items[key]
        rows = []
        records = []
        for point, item, rev in (("then", past, job["landing"]), ("later", now, job["checkout"])):
            dest = out / (key + "." + point + ".json")
            summary, data = attempt(item, rev, past["spec"], envroot, dest)
            rows.append(dict(**job, point=point, **summary))
            records.append(dict(id=key, point=point, **data))
        return rows, records

    result = []
    buf = []
    with ThreadPoolExecutor(workers) as pool:
        for i, (rows, audit) in enumerate(pool.map(one, jobs[:limit]), 1):
            result.extend(rows)
            buf.extend(audit)
            if i % 20 == 0:
                print(i, "older trials complete", flush=True)
    if len(result) == 318:
        table(ROOT / "paper/survival.csv", result)
        lines(ROOT / "paper/reversals.jsonl", buf)
    for point in ("then", "later"):
        group = [row for row in result if row["point"] == point]
        print(
            point,
            len(group),
            {
                k: sum(row[k] for row in group)
                for k in ("pass_any", "reversed", "eligible", "initial_hit", "protected")
            },
            Counter(r["revert_status"] for r in group),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--limit", type=int, default=159)
    a = p.parse_args()
    folder = a.envs.resolve()
    check_env(folder)
    summarize(population(), folder, a.out.resolve(), a.workers, a.limit)
