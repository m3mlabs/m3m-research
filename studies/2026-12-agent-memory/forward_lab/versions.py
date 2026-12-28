"""Reconcile launch fingerprints with per-session Claude Code initialization."""

import argparse
import csv
import json
from pathlib import Path

from native_lab.bundle import require

from .archive import OUT, load
from .metrics import csv_text
from .reader_archive import version
from .write import folder

NAME = "forward-builds.csv"


def build(raw, rows):
    for r in rows:
        if r["model"] != "sonnet":
            continue
        path = folder(raw, r["case"], r["arm"]) / "client.json"
        trace = json.loads(path.read_text())["trace"]
        observed = version(trace)
        require(observed, "Missing init in raw transcript")
        yield dict(
            case=r["case"],
            arm=r["arm"],
            order=r["order"],
            launcher=r["fingerprint"]["client"].split()[0],
            session=observed,
        )


def ledger(out=OUT, writers=None):
    if writers is None:
        writers = load(out)
    primary = [r for r in writers if r["arm"] != "checked"]
    with (out / NAME).open(newline="") as f:
        records = list(csv.DictReader(f))
    by_run = {(int(r["case"]), r["arm"]): r for r in records}
    require(len(records) == len(by_run), "Duplicate build report")
    result = {}
    for r in primary:
        key = r["case"], r["arm"]
        if r["model"] == "sonnet":
            row = by_run.pop(key)
            require(r["order"] == int(row["order"]), "Wrong run number")
            require(r["fingerprint"]["client"] == row["launcher"] + " (Claude Code)", "Bad launcher")
            result[key] = row["session"]
        else:
            result[key] = r["fingerprint"]["client"]
    require(not by_run, "Unexpected session")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--results", type=Path, default=OUT)
    a = p.parse_args()
    rows = [r for r in load(a.results) if r["arm"] != "checked"]
    (a.results / NAME).write_text(csv_text(list(build(a.raw, rows))))
    print("Session builds checked", len(ledger(a.results)))
