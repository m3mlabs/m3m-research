"""Pinned Python replay population. No chosen failure or target-dependent sorting."""

import argparse
import csv
import json
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.catalog import catalog, parquet_rows
from replay_lab.controls import PACKAGES, judge, observe, paths, preflight
from replay_lab.fresh import MODULES
from replay_lab.recheck import assigned
from replay_lab.sources import RAW, repositories

from .design import ROOT


def population():
    with (ROOT / "results/replay.csv").open() as file:
        jobs = {r["id"]: r for r in csv.DictReader(file) if r["twice"] == "1"}
    cases = {k: (env, t) for k, env, t in assigned(RAW, True) if k in jobs}
    if len(cases) != 167 or set(cases) != set(jobs):
        raise ValueError("Population changed")
    repos = {n: p for n, p, _ in repositories(RAW)}
    refs = catalog(RAW)
    tasks = {
        r["instance_id"].lower(): r
        for s, p, i, r in parquet_rows(RAW, select=set(jobs), labels=True)
        if refs[r["instance_id"].lower()]["origin"] == [s, p, i]
    }
    data = {}
    for k, row in jobs.items():
        env, meta = cases[k]
        task = tasks[k]
        if not (
            refs[k]["base"] == task["base_commit"]
            and row["opening_base"] == meta["base"]
            and row["project"] == meta["repo"]
            and digest(task["patch"].encode()) == refs[k]["code"]
            and digest(task["test_patch"].encode()) == refs[k]["tests"]
            and meta["base_time"] < meta["created"]
        ):
            raise ValueError("Opening mismatch")
        data[k] = dict(meta=meta, environment=env, job=row, spec=task, mirror=repos[meta["repo"]])
    return data


def envs(folder):
    return {
        ("controls", "3.12.14"): folder / "grader",
        ("controls", "3.9.25"): folder / "grader39",
        ("fresh", "3.9.25"): folder / "fresh39",
        ("fresh", "3.12.14"): folder / "fresh312",
    }


def runtime(item, folder):
    t = item["meta"]
    data = item["spec"]
    runtime = envs(folder)[item["environment"]]
    tree = git(item["mirror"], "archive", "--format=tar", t["base"])
    module = (PACKAGES | MODULES)[t["repo"]]
    return runtime, tree, module, paths(data)


def audit(folder, out, workers=3):
    folder = folder.resolve()
    for (label, version), path in envs(folder).items():
        pt = "7.4.4" if (label, version) == ("fresh", "3.9.25") else "8.3.3"
        if preflight(path, pt) != version:
            raise ValueError("Bad test environment")
    items = population()

    def check(k):
        item = items[k]
        data = item["spec"]
        args = runtime(item, folder)
        try:
            before = observe(*args, [data["test_patch"]])
            after = observe(*args, [data["test_patch"], data["patch"]])
            verdict = judge(data, before, after)
            receipt = dict(id=k, before=before, after=after, verdict=verdict)
        except subprocess.TimeoutExpired:
            receipt = dict(id=k, verdict=dict(status="timeout"))
        (out / "proof" / (k + ".json")).write_text(json.dumps(receipt))
        return dict(id=k, **receipt["verdict"])

    (out / "proof").mkdir(exist_ok=True, parents=True)
    count = Counter()
    with (out / "controls.jsonl").open("x") as f, ThreadPoolExecutor(workers) as pool:
        for ver in pool.map(check, items):
            print(json.dumps(ver), file=f, flush=True)
            count[ver["status"]] += 1
            if count.total() % 20 == 0 or ver["status"] != "reproduced":
                print(count.total(), dict(count), flush=True)
    print(dict(count))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--envs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    audit(args.envs, args.out, args.workers)
