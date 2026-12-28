"""P repeat. Reproduce a selected contrast with exactly the same Opus inputs."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from random import Random

from . import adjudicate, recheck
from .budget import guard
from .collect import allocate, write
from .effects import DEST, data
from .local import packets
from .packets import clean, tag
from .patch_records import checked, controls
from .real import population
from .repair import request
from .score import get, lines, table
from .strong import call

NAME = "replication"
PLAN = DEST / (NAME + ".jsonl")
CUTOFF = datetime(2026, 12, 23, 11, 15, tzinfo=timezone.utc)
ARMS = ("archive", "summary")
CLASSES = ("restates", "adjacent")


def schedule(new=False):
    labels = {r["id"]: r["transfer"] for r in data("note-review") if r["transfer"] in CLASSES}
    assert Counter(labels.values()) == dict(restates=45, adjacent=62)
    queue = []
    gen = Random(3348571)
    for i in range(3):
        keys = sorted(labels)
        gen.shuffle(keys)
        for key in keys:
            pair = list(ARMS)
            gen.shuffle(pair)
            queue.append(dict(id=key, copy=i, transfer=labels[key], arms=pair))
    if not new:
        assert PLAN.exists()
    lines(PLAN, queue)
    return queue


def planned(folder, initial=False):
    baseline = {(r["id"], r["arm"]): r for r in data("strong-repairs")}
    pack, _ = packets(folder)
    for row in schedule(initial):
        key = row["id"]
        p = pack[key]
        source = get(folder / "authors" / (p["origin"] + ".json"))
        note = clean(source["note"])
        assert note.strip()
        query = {}
        for arm in row["arms"]:
            additional = note if arm == "summary" else ""
            msg = request(p, additional)
            sig = tag(json.dumps(msg, separators=(",", ":")))
            old = baseline[key, arm]
            assert sig == old["request"] and tag(additional) == old["note_input"]
            path = folder / NAME / f"{key}.{row['copy']}.{arm}.json"
            query[arm] = (path, msg, sig, additional)
        yield row, p, query


def collect(folder, retry, *, close=CUTOFF):
    root = folder / NAME
    root.mkdir(exist_ok=True)
    for j, (row, _, query) in enumerate(planned(folder), 1):
        if datetime.now(timezone.utc) >= close:
            print("Closed at fixed time.")
            return
        k, i = row["id"], row["copy"]
        for a, (path, msg, sig, _) in query.items():
            if path.exists():
                assert get(path)["request_hash"] == sig
                continue
            folder_name = root / "receipts" / k / f"{i}.{a}"
            run = allocate(folder_name, retry)
            run.mkdir(parents=True)
            out, trace = call(msg, run / "trace.jsonl", "opus")
            assert out["request_hash"] == sig
            write(path, dict(id=k, copy=i, seed=None, arm=a, reuse=None, **out))
            print(j, k, i, a, out["seconds"], out["tokens"], flush=True)
            guard(root, "opus", 76, trace)


def design(folder, incomplete):
    cells = defaultdict(list)
    for row, _, query in planned(folder):
        for arm, (path, _, _, _) in query.items():
            if not incomplete or path.exists():
                cells[row["id"]].append((row["copy"], arm))
    return cells


def audit(folder, incomplete):
    items = population()
    matches = design(folder, incomplete)
    grades = {}
    for key in matches:
        before, controls_used = controls(folder, items[key])
        record = get(recheck.score_path(folder, NAME, key))
        assert record["id"] == key
        assert [x["status"] for x in controls_used] == record["calibration"]
        by = {(r["copy"], r["arm"]): r for r in record["scores"]}
        assert len(by) == len(record["scores"]) and set(by) == set(matches[key])
        grades[key] = (before, by)
    result = []
    for row, pack, query in planned(folder):
        k, i = row["id"], row["copy"]
        for a, (path, _, _, extra) in query.items():
            if not path.exists() and incomplete:
                continue
            raw = get(path)
            assert raw["reuse"] is None
            before, scores = grades[k]
            v = checked(
                folder, "strong", pack, row, scores[i, a], raw, None, extra, before, items[k]
            )
            assert not v["patch"] or v["repeat_hash"]
            result.append(v)
    assert len(result) == sum(map(len, matches.values()))
    table(DEST / "replication-repairs.csv", result)
    print(len(result), "requests verified against discovery digests")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["plan", "run", "grade", "repeat", "audit"])
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--envs", type=Path)
    p.add_argument("--retry", action="store_true")
    p.add_argument("--incomplete", action="store_true")
    args = p.parse_args()
    d = args.out.resolve()
    if args.phase == "plan":
        scheduled = list(planned(d, True))
        assert len(scheduled) == 321
        print(len(scheduled), "pairs", Counter(r["arms"][0] for r, _, _ in scheduled))
    if args.phase == "run":
        collect(d, args.retry)
    if args.phase == "grade":
        adjudicate.run(d, args.envs.resolve(), 2, NAME, design(d, args.incomplete))
    if args.phase == "repeat":
        recheck.run(d, args.envs.resolve(), NAME, None, 2)
    if args.phase == "audit":
        audit(d, args.incomplete)
