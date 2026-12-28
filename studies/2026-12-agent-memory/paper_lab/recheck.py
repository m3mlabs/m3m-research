"""Independent reexecution of each distinct parsed or complete public submission."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.controls import judge

from .adjudicate import calibration, identifier, test
from .collect import write
from .effects import lines_of
from .handoff import previous
from .local import packets
from .real import population, runtime
from .repair import parse
from .score import get
from .survival import check_env


def outcome(spec, before, after):
    decision = judge(spec, before, after) if before is not None else dict(status="control")
    if "error" in after:
        decision["error"] = after["error"]
        if "code" in after:
            decision["code"] = after["code"]
    return dict(**decision, resolved=decision["status"] == "reproduced")


def score_path(folder, variant, key):
    name = "scores" if variant == "readers" else variant + "-scores"
    return folder / name / (key + ".json")


def post_path(folder, key, signature):
    return folder / "checks" / (key + "." + signature + ".json")


def repeat_path(folder, key, signature, full=False):
    return folder / ("field-repeat" if full else "repeat") / (key + "." + signature + ".json")


def planned(folder, packet, variant, field):
    key = packet["id"]
    if variant == "field":
        for arm in packet["arms"] if packet["count"] else ["reset"]:
            path = previous(field / key / arm)
            if not path or not (path / "verdict.json").exists():
                return
            original = get(path / "verdict.json")
            patch = get(path / "source.json")["changes"]
            if patch:
                yield identifier(patch), patch, original["after"], original["resolved"]
        return
    result = score_path(folder, variant, key)
    if not result.exists():
        return
    for row in get(result)["scores"]:
        if "patch" in row:
            patch = row["patch"]
            raw = get(folder / variant / f"{key}.{row['copy']}.{row['arm']}.json")
            edits = parse(raw["visible"], packet["allowed"])
            assert identifier(edits) == patch
            yield patch, edits, get(post_path(folder, key, patch)), row["resolved"]


def run(folder, env, variant, field, workers):
    check_env(env)
    items = population()
    full = variant == "field"
    todo = []
    if full:
        queue = lines_of("field")
    else:
        members, fixed = packets(folder)
        queue = [members[row["id"]] for row in fixed if row["copy"] == 0]
    for packet in queue:
        key = packet["id"]
        unique = {}
        any_match = False
        for sig, edits, first, ok in planned(folder, packet, variant, field):
            any_match |= ok
            path = repeat_path(folder, key, sig, full)
            path.parent.mkdir(exist_ok=True)
            if not path.exists():
                unique.setdefault(sig, (edits, first, ok, path))
        if unique:
            todo.append((not any_match, key, unique))
    todo.sort(key=lambda x: x[0])
    print(len(todo), "tasks", sum(len(r[-1]) for r in todo), "fresh evaluations", flush=True)

    def one(job):
        _, key, entries = job
        item = items[key]
        args = runtime(item, env)
        before, _ = calibration(folder, key, item, args)
        changed = Counter()
        for patch, (edits, original, passed, path) in entries.items():
            assert identifier(edits) == patch
            first = outcome(item["spec"], before, original)
            assert first["resolved"] == passed
            submit = dict(complete_files=edits) if full else dict(changes=edits)
            after = test(args, item, **submit)
            again = outcome(item["spec"], before, after)
            write(path, dict(id=key, patch=patch, first=first, repeat=again, after=after))
            changed["checked"] += 1
            changed["disagreed"] += int(again["resolved"] != passed)
        return changed

    observed = Counter()
    with ThreadPoolExecutor(workers) as pool:
        for i, counts in enumerate(pool.map(one, todo), 1):
            observed.update(counts)
            if i % 20 == 0:
                print(i, "of", len(todo), flush=True)
    print("Repeat evaluations", dict(observed))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--variant", choices=["readers", "strong", "direct", "field"], required=True)
    p.add_argument("--field", type=Path)
    args = p.parse_args()
    if args.variant == "field" and not args.field:
        p.error("--field requires a path to field submissions")
    run(args.out.resolve(), args.envs.resolve(), args.variant, args.field, args.workers)
