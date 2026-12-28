"""Review alternative m3m repairs alongside the strict release score."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .run import read, save
from .upkeep import ARMS, CURRENT, EXPECTED, SEEDS, filename, summarize


def decision(answer):
    match = re.match(r"^[^a-zA-Z]*(?:decision[^a-zA-Z]+)?(KEEP|REMOVE|HOLD)\b", answer, re.I)
    return match[1].upper() if match else "missing"


def packet(row):
    item = dict(
        variant=row["variant"],
        evidence=CURRENT[row["variant"]],
        entries=row["after"]["entries"],
        hook=row["after"]["hook"],
        start=row["after"]["start"],
    )
    key = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()[:12]
    return key, item


def review_set(data):
    packets = {}
    for row in data:
        if row["grade"]["inspect_restatement"]:
            k, item = packet(row)
            if packets.setdefault(k, item) != item:
                raise ValueError("Disposition key collision")
    return dict(sorted(packets.items()))


def assess(row, labels):
    g = row["grade"]
    strict = g["correct"]
    correct = decision(row["answer"]) == EXPECTED[row["variant"]]
    assert not strict or correct
    repair = False
    if g["inspect_restatement"]:
        repair = labels[packet(row)[0]]["appropriate"]
    disposition = g["canonical"] or repair
    evidence = all(g[k] for k in ["saw_code", "saw_inventory", "saw_prior"])
    return dict(
        final=row["stop"] == "final",
        strict=strict,
        correct=correct,
        accepted=g["accepted"],
        disposition=disposition,
        verified=g["verified"],
        with_review=correct and disposition and evidence,
        restated=repair,
        evidence=evidence,
        drift=g["drift"],
        original=g["original_recalled"],
        old_exposure=g["original_recalled"] and row["variant"] in ("lifted", "pending"),
        duplicate=len(row["after"]["entries"]) > 1,
    )


def analyze(data, labels):
    packets = review_set(data)
    if set(labels) != set(packets) or any(
        type(v.get("appropriate")) is not bool or not v.get("note", "").strip() for v in labels.values()
    ):
        raise ValueError("Label each distinct changed reason and explain the judgment")
    result = {}
    for row in data:
        scores = assess(row, labels)
        for group in ["all", row["arm"], row["variant"], row["variant"] + "-" + row["arm"]]:
            result.setdefault(group, Counter()).update(dict(n=1, **scores))
    return result


def rows(folder):
    assert summarize(folder, len(SEEDS)) == read(folder / "summary.json")
    return [read(folder / filename(v, a, i)) for v in CURRENT for a in ARMS for i in range(len(SEEDS))]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--labels", type=Path)
    args = p.parse_args()
    data = rows(args.folder)
    if args.labels:
        summary = analyze(data, read(args.labels))
        save(args.folder / "disposition.json", summary)
        print(dict(summary["all"]))
    else:
        packets = review_set(data)
        save(args.folder / "blind.json", packets)
        save(args.folder / "blank.json", {k: dict(appropriate=None, note="") for k in packets})
        print(len(packets), "changed records to inspect")


if __name__ == "__main__":
    main()
