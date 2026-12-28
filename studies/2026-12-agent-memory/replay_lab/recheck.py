"""Rerun primary checks whenever the assignment had to move to an earlier commit."""

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .catalog import catalog, encode, parquet_rows
from .controls import grade, preflight
from .fresh import MODULES
from .opening import adjust
from .sources import RAW, datasets, repositories
from .timeline import load


def assigned(raw, repeat=False):
    rows = {r["id"]: r for r in load(raw)}
    opening = {r["id"]: r for r in map(json.loads, (raw / "opening.jsonl").read_text().splitlines())}
    moved = (
        {r["id"]: r for r in map(json.loads, (raw / "recheck.jsonl").read_text().splitlines())}
        if repeat
        else {}
    )
    for panel in ("controls", "fresh"):
        for path in sorted((raw / panel).glob("*.jsonl")):
            for r in map(json.loads, path.read_text().splitlines()):
                key = r["id"]
                state = opening.get(key, {}).get("state")
                if state not in ("original", "rewound"):
                    continue
                if repeat:
                    first = moved[key] if state == "rewound" else r
                    if first["status"] not in ("reproduced", "no_exact_flip"):
                        continue
                if repeat or state == "rewound":
                    yield key, (panel, r["python"]), adjust(rows[key], opening[key])


def recheck(raw, envs, workers, repeat=False):
    for (panel, version), path in envs.items():
        pytest = "7.4.4" if (version == "3.9.25" and panel == "fresh") else "8.3.3"
        if preflight(path, pytest) != version:
            raise ValueError("Wrong runtime")
    datasets(raw)
    repos = {n: path for n, path, _ in repositories(raw)}
    records = catalog(raw)
    todo = {k: (env, c) for k, env, c in assigned(raw, repeat)}
    tasks = {
        row["instance_id"].lower(): row
        for s, f, i, row in parquet_rows(raw, select=set(todo), labels=True)
        if records[row["instance_id"].lower()]["origin"] == [s, f, i]
    }

    def check(key):
        env, c = todo[key]
        before = records[key]
        if tasks[key]["base_commit"] != before["base"] or c["repo"] != before["repo"]:
            raise ValueError("Unmatched original task")
        rec = dict(before, base=c["base"])
        data = dict(tasks[key], base_commit=c["base"])
        report = grade(envs[env], repos[rec["repo"]], rec, data, module=MODULES.get(rec["repo"]))
        return dict(id=key, base=rec["base"], python=env[1], **report)

    counts = Counter()
    path = "repeat.jsonl" if repeat else "recheck.jsonl"
    with ThreadPoolExecutor(max_workers=workers) as pool, (raw / path).open("w") as log:
        for r in pool.map(check, todo):
            print(encode(r), file=log, flush=True)
            counts[r["status"]] += 1
            if counts.total() % 25 == 0:
                print(counts.total(), len(todo), dict(counts), flush=True)
    print(counts.total(), dict(counts))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument(
        "--repeat",
        action="store_true",
        help="Check stability of exact controls and missed flips on the earlier snapshot",
    )
    args = p.parse_args()
    folder = args.envs.resolve()
    mapping = {
        ("controls", "3.12.14"): folder / "grader",
        ("controls", "3.9.25"): folder / "grader39",
        ("fresh", "3.9.25"): folder / "fresh39",
        ("fresh", "3.12.14"): folder / "fresh312",
    }
    recheck(args.raw.resolve(), mapping, args.workers, args.repeat)
