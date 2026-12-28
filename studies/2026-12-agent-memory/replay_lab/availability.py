"""Check which integrated discussions became available between checkout and assignment."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from .dataset import index, sheet
from .opening import adjust, table
from .session import archive, at_assignment, fingerprint, iso
from .sources import HERE, RAW
from .timeline import load


def difference(group, docs, t, row):
    old, before = archive(group, docs, t)
    new, after = archive(group, docs, at_assignment(t))
    if (
        row["opening_base"] != t["base"]
        or row["opened"] != iso(t["created"])
        or row["document_hash"] != fingerprint(old)
        or int(row["worklog"]) != len(before)
    ):
        raise ValueError("Unverified input")
    if old == new:
        return None
    if not (
        old.keys() <= new.keys()
        and all(name.startswith("worklog/") or old[name] == new[name] for name in old)
    ):
        raise ValueError("Changed the assignment itself")
    added = [r["id"] for r in after if r not in before]
    return dict(
        id=t["id"],
        checkout=t["base"],
        opened=row["opened"],
        previous_hash=row["document_hash"],
        documents=fingerprint(new),
        prior_documents=len(after),
        additional="|".join(added),
        updated=sum(new[k] != v for k, v in old.items()),
    )


def changes(raw, folder):
    with (folder / "replay.csv").open() as f:
        queue = index(r for r in csv.DictReader(f) if r["in_queue"] == "1" and r["reviewable"] == "1")
    cuts = table(raw)
    grouped = defaultdict(list)
    for r in load(raw):
        grouped[r["repo"]].append(r)
    deltas = []
    for slug, group in grouped.items():
        relevant = [t for t in group if t["id"] in queue]
        if not relevant:
            continue
        docs = json.loads((raw / "events" / (slug.replace("/", "__") + ".json")).read_text())
        for t in relevant:
            key = t["id"]
            delta = difference(group, docs, adjust(t, cuts[key]), queue.pop(key))
            if delta:
                deltas.append(delta)
    if queue:
        raise ValueError("Unprocessed cases")
    return sorted(deltas, key=lambda d: d["id"])


def read_changes(folder):
    with (folder / "replay-availability.csv").open() as f:
        return index(csv.DictReader(f))


def build(raw, folder, verify):
    deltas = changes(raw, folder)
    path = folder / "replay-availability.csv"
    if verify:
        if path.read_bytes() != sheet(deltas).encode():
            raise ValueError("Changed assignment evidence")
    else:
        path.write_text(sheet(deltas))
    print(
        len(deltas),
        "changed archives,",
        sum(bool(d["additional"]) for d in deltas),
        "with additional integrated work,",
        sum(d["updated"] for d in deltas),
        "updated documents.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    build(args.raw, HERE.parent / "results", args.verify)
