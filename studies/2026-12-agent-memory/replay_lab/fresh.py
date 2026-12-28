"""A separate eligibility check outside earlier projects. Include every dated request in five projects."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .catalog import catalog, encode, parquet_rows
from .controls import grade, preflight
from .sources import RAW, datasets, repositories
from .timeline import dated, load

MODULES = {
    "pydata/xarray": "xarray",
    "hypothesisworks/hypothesis": "hypothesis",
    "s-knibbs/dataclasses-jsonschema": "dataclasses_jsonschema",
    "theacodes/nox": "nox",
    "apiflask/apiflask": "apiflask",
}


def runtime_id(row):
    return "39" if row["landed"] < 1672531200 else "312"


def run(raw, old, new, workers, only):
    if preflight(old, "7.4.4") != "3.9.25" or preflight(new) != "3.12.14":
        raise ValueError("Wrong verification runtimes")
    records = catalog(raw)
    datasets(raw)
    selected = {
        r["id"]: r for r in dated(load(raw)) if r["repo"] in MODULES and (not only or r["repo"] in only)
    }
    repos = {k: path for k, path, _ in repositories(raw) if k in MODULES}
    tasks = {
        row["instance_id"].lower(): row
        for s, f, i, row in parquet_rows(raw, select=set(selected), labels=True)
        if records[row["instance_id"].lower()]["origin"] == [s, f, i]
    }
    out = raw / "fresh"
    out.mkdir(exist_ok=True)

    def check(key):
        rec = selected[key]
        name = rec["repo"]
        v = runtime_id(rec)
        report = grade(
            old if v == "39" else new, repos[name], records[key], tasks[key], module=MODULES[name]
        )
        return dict(id=key, python="3.9.25" if v == "39" else "3.12.14", **report)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for name in sorted(
            set(r["repo"] for r in selected.values()), key=lambda s: (s == "pydata/xarray", s)
        ):
            cases = [k for k, r in selected.items() if r["repo"] == name]
            counts = Counter()
            with (out / (name.replace("/", "__") + ".jsonl")).open("w") as log:
                for r in pool.map(check, cases):
                    counts[r["status"]] += 1
                    print(encode(r), file=log, flush=True)
                    if counts.total() % 50 == 0:
                        print(name, counts.total(), dict(counts), flush=True)
            print(name, counts.total(), dict(counts), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--old", type=Path, required=True)
    p.add_argument("--new", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--only", nargs="+", choices=MODULES)
    a = p.parse_args()
    run(a.raw.resolve(), a.old.resolve(), a.new.resolve(), a.workers, a.only)
