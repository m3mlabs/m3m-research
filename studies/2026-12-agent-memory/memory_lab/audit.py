"""Export writer bundles for masked review and join labels after grading."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from .episodes import BASE, BY_NAME
from .measure import summarize
from .run import read, save

FIELDS = ("true", "useful", "actionable", "grounded", "extra")


def extract(case, mems):
    mems = sorted(
        (dict(reason=m["reason"], spans=sorted(m["spans"])) for m in mems),
        key=lambda m: (m["reason"], m["spans"]),
    )
    content = dict(case=case, memories=mems)
    key = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()[:12]
    return key, content


def packets(rows):
    out = {}
    for (case, arm, _), row in rows.items():
        if arm not in ("writer", "bare") or not row["memories"]:
            continue
        key, content = extract(case, row["memories"])
        if key in out and out[key] != content:
            raise ValueError("Bundle identifier collision")
        out[key] = content
    return dict(sorted(out.items()))


def export(rows, folder):
    bundle = packets(rows)
    save(folder / "blind.json", bundle)
    keys = {b["case"] for b in bundle.values()}
    save(folder / "source.json", dict(tasks={k: BY_NAME[k].writer for k in sorted(keys)}, files=BASE))
    save(folder / "blank.json", {k: dict.fromkeys(FIELDS) | {"note": ""} for k in bundle})


def verify_labels(bundle, labels):
    if bundle.keys() != labels.keys():
        raise ValueError("Label set does not match the deduplicated bundles")
    for key, label in labels.items():
        if any(type(label.get(field)) is not bool for field in FIELDS):
            raise ValueError(f"Specify true or false for every decision in {key}")
        if not isinstance(label.get("note"), str) or not label["note"].strip():
            raise ValueError(f"Review note missing for {key}")


def attach(rows, labels):
    verify_labels(packets(rows), labels)
    summary = {}
    for (case, arm, _), row in rows.items():
        if arm not in ("writer", "bare"):
            continue
        agg = summary.setdefault(arm, {})
        bucket = (
            "control"
            if case == "welcome"
            else "conversation"
            if case in {"hosted", "onsite", "quota"}
            else "record"
        )
        counts = agg.setdefault(bucket, Counter())
        counts["reviews"] += 1
        if not row["memories"]:
            continue
        key, _ = extract(case, row["memories"])
        decisions = labels[key]
        accepted = all(decisions[field] for field in FIELDS if field != "extra")
        row["audit"] = dict(**decisions, complete=accepted, key=key)
        counts["writes"] += 1
        counts["complete"] += int(accepted)
        counts.update({field: int(decisions[field]) for field in FIELDS})
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--count", type=int, default=8)
    p.add_argument("--labels", type=Path)
    args = p.parse_args()
    _, rows = summarize(args.folder, args.count)
    if args.labels:
        summary = attach(rows, read(args.labels))
        save(args.folder / "audit.json", summary)
        print(json.dumps(summary, indent=2))
    else:
        export(rows, args.folder)
        print(len(packets(rows)), "distinct bundles to read")


if __name__ == "__main__":
    main()
