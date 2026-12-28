"""Replay assigned earlier decisions on later work. No participant processes."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.controls import PACKAGES, paths
from replay_lab.fresh import MODULES

from .adjudicate import identifier
from .after_execute import execute, fingerprints
from .after_plan import frame
from .collect import write
from .effects import DEST, lines_of
from .effects import bundle as group
from .patch_records import controls
from .real import envs, population
from .recheck import outcome
from .represent import sections
from .score import get, lines
from .survival import bundle, check_env


def read_body(parent, sig):
    files = get(parent / "after/bodies" / (sig + ".json"))
    assert files and identifier(files) == sig
    return files


def runner(parent, item, rev):
    t = item["meta"]
    return (
        envs(parent)[item["environment"]],
        bundle(item["mirror"], rev),
        (PACKAGES | MODULES)[t["repo"]],
        paths(item["spec"]),
    )


def trials(parent, args, item, link, mode, files, *, reverse="", watch=()):
    # Each receipt is immutable. Sharing is by complete files within one later task.
    k, n = link["id"], link["number"]
    root = parent / "after" / mode
    fingerprint = fingerprints(n, files, watch, reverse)
    assert fingerprint["probe"] == link["probe"]
    rev = link["landing"] if mode == "landing" else link["base"]
    spec = dict(**fingerprint, id=k, rev=rev, mode=mode)
    results = []
    for i in range(1, 2 if watch else 3):
        key = dict(**spec, trial=i)
        path = root / (identifier(key) + ".json")
        if not path.exists():
            raw = execute(
                args, item, files, n, reverse=reverse, watch=watch, grader=mode == "later"
            )
            write(path, dict(key=key, result=raw))
        receipt = get(path)
        assert key == receipt["key"]
        raw = receipt["result"]
        if mode == "later":
            before, _ = controls(parent / "real", item)
            assert before and raw.get("status") not in ("patch_conflict", "unsafe")
            decision = outcome(item["spec"], before, raw)
            status = {
                s: decision.get(s)
                for s in ("status", "resolved", "required", "flipped", "lost", "missing", "error")
            }
            status.update(raw_hash=identifier(raw), total=len(raw.get("outcomes", {})))
            raw = status
        results.append(raw)
    return dict(**spec, runs=results)


def passes(r):
    return all(v["status"] == "pass" for v in r["runs"])


def run(parent, phase, workers):
    if not __debug__:
        raise SystemExit("Checks must be enabled")
    items = population()
    meta = list(frame(items))
    assert meta == lines_of("after-frame")
    links = lines_of("after-links")
    book = group(links, lambda r: r["id"])
    edits = group(lines_of("after-edits"), lambda r: r["id"])
    answers = {r["id"]: r["variant"] for r in lines_of("after-inputs") if r["panel"] == "reference"}
    assert len(links) == 440 and len(book) == 121 and book.keys() == answers.keys() == edits.keys()
    check_env(parent)
    for name in ("landing", "before", "solution", "observer", "candidate", "undo", "later"):
        (parent / "after" / name).mkdir(exist_ok=True)

    def landing(entry):
        item = items[entry["id"]]
        args = runner(parent, item, entry["landing"])
        return [trials(parent, args, item, entry, "landing", {})]

    def inspect(k):
        output = []
        item = items[k]
        args = runner(parent, item, item["meta"]["base"])
        selected = sorted({p for r in edits[k] for p in r["spans"]})
        assert selected
        accepted = read_body(parent, answers[k])
        if phase == "variants":
            candidates = [
                read_body(parent, v["variant"]) for v in edits[k] if v["variant"] != answers[k]
            ]
        for link in book[k]:
            if phase == "variants":
                for body in candidates:
                    output.append(trials(parent, args, item, link, "candidate", body))
                continue
            before = trials(parent, args, item, link, "before", {})
            after = trials(parent, args, item, link, "solution", accepted)
            if phase == "history":
                output.extend(
                    [
                        before,
                        after,
                        trials(parent, args, item, link, "observer", {}, watch=selected),
                    ]
                )
                continue
            assert phase == "reverse"
            if passes(before) and passes(after):
                earlier = items[link["earlier"]]
                patch = "".join(sections(earlier).values())
                edit = trials(parent, args, item, link, "undo", accepted, reverse=patch)
                output.append(edit)
                states = {v["status"] for v in edit["runs"]}
                if "patch_conflict" in states:
                    assert states == {"patch_conflict"}
                elif not passes(edit):
                    output.append(
                        trials(parent, args, item, link, "later", accepted, reverse=patch)
                    )
        return output

    print(phase, len(book), "jobs", flush=True)
    if phase == "history":
        fn, queue = landing, [r for r in meta if "number" in r]
        assert len(queue) == 24
    else:
        fn, queue = inspect, sorted(book)
    out = []
    with ThreadPoolExecutor(workers) as pool:
        if phase == "history":
            out = [v for arr in pool.map(fn, queue) for v in arr]
            print("Read", len(out), "landings", flush=True)
            fn, queue = inspect, sorted(book)
        for n, records in enumerate(pool.map(fn, queue), 1):
            out.extend(records)
            print(phase, n, "of", len(queue), len(out), "records", flush=True)
    assert phase != "history" or len(out) == 1344
    assert phase != "variants" or len(out) == 2422
    lines(DEST / ("after-" + phase + ".jsonl"), out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["history", "variants", "reverse", "all"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    for step in ("history", "variants", "reverse") if a.phase == "all" else (a.phase,):
        run(a.root.resolve(), step, a.workers)
