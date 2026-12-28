"""Check the earlier test in the later checkout, without importing its earlier implementation."""

import argparse
import io
import json
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .adjudicate import identifier
from .after_execute import invoke
from .after_plan import frame
from .after_run import read_body, runner
from .collect import write
from .effects import DEST, data, lines_of
from .packets import tag
from .real import population
from .represent import sections
from .score import get, lines
from .survival import EXACT, change, check_env, files_at, overlay


def observe(args, item, selector, edits, reverse, *, program=EXACT):
    env, archive, module, tests = args
    if archive is None:
        return {"status": "unsafe"}
    with tempfile.TemporaryDirectory(prefix="earlier-selector-") as path:
        root = Path(path).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as z:
            z.extractall(root, filter="data")
        overlay(
            root, edits, set(tests) | set(item["meta"]["test_paths"]) | {selector.split("::")[0]}
        )
        if reverse:
            assert change(root, reverse, True)
        if not change(root, item["spec"]["test_patch"], False):
            return {"status": "test_patch_conflict"}
        paths = files_at(root, [selector])
        if not paths:
            return {"status": "no_file"}
        err, raw = invoke(env, root, program, [module, json.dumps([selector]), *paths], 205)
        mark = b"\n__OUTCOME__"
        if err or mark not in raw:
            return {"status": err or "unavailable"}
        result = json.loads(raw.rsplit(mark, 1)[1])
        assert set(result["outcomes"]).issubset([selector])
        status = "ran" if result["exit"] in (0, 1) else "collection"
        return dict(status=status, **result)


def plan(phase):
    changes = {r["id"]: r["variant"] for r in lines_of("after-inputs") if r["panel"] == "reference"}
    if phase == "controls":
        for r in lines_of("after-links"):
            yield r["number"], r["id"], "solution", changes[r["id"]]
        return
    for r in data("after-pairs"):
        if r["undo"] not in ("", "patch_conflict"):
            yield int(r["number"]), r["id"], "undo", changes[r["id"]]
    variations = {
        (int(r["number"]), r["id"], r["variant"])
        for r in data("after-changes")
        if r["grade"] == "1"
    }
    for n, k in sorted({(n, k) for n, k, _ in variations}):
        yield n, k, "opening", identifier({})
    for n, k, v in sorted(variations):
        yield n, k, "submission", v


def run(root, workers, phase):
    check_env(root)
    items = population()
    assert list(frame(items)) == lines_of("after-frame")
    earlier = {
        int(r["number"]): r
        for r in data("choices-reference")
        if r["tree"] == "accepted" and r["probe"]
    }
    assert len(earlier) == 24
    log = root / "after" / "selectors"
    log.mkdir(exist_ok=True)
    queue = list(plan(phase))
    assert len(set(queue)) == len(queue)

    def check(row):
        n, k, mode, v = row
        item = items[k]
        t = item["meta"]
        selector = earlier[n]["selector"]
        old = items[earlier[n]["id"]]
        assert selector in old["spec"]["FAIL_TO_PASS"]
        reverse = "".join(sections(old).values()) if mode == "undo" else ""
        files = {} if mode == "opening" else read_body(root, v)
        assert identifier(files) == v
        args = runner(root, item, t["base"])
        setup = dict(
            number=n,
            id=k,
            earlier=earlier[n]["id"],
            mode=mode,
            rev=t["base"],
            selector=selector,
            variant=v,
            reversal=tag(reverse) if reverse else "",
            program=tag(EXACT),
            later_files=args[3],
            test=tag(item["spec"]["test_patch"]),
        )
        results = []
        for trial in (1, 2):
            key = dict(**setup, trial=trial)
            dest = log / (identifier(key) + ".json")
            if not dest.exists():
                observation = observe(args, item, selector, files, reverse)
                write(dest, dict(key=key, result=observation))
            saved = get(dest)
            assert saved["key"] == key
            results.append(saved["result"])
        return dict(**setup, runs=results)

    output = []
    with ThreadPoolExecutor(workers) as pool:
        for i, result in enumerate(pool.map(check, queue), 1):
            output.append(result)
            if i % 10 == 0 or i == len(queue):
                print(phase, i, "of", len(queue), flush=True)
    lines(DEST / ("after-selector-" + phase + ".jsonl"), output)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["controls", "alterations"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", default=1, type=int)
    a = p.parse_args()
    if not __debug__ or a.workers < 1:
        raise SystemExit("Checks and at least one worker are required")
    run(a.root.resolve(), a.workers, a.phase)
