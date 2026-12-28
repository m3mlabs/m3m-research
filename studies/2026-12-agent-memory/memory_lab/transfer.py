"""Validate the historical branches and score each seed's pair of verdicts."""

from __future__ import annotations

import argparse
import hashlib
import re
from collections import Counter
from pathlib import Path
from statistics import mean

from .historical import ARMS, PATCHES, score
from .measure import paired
from .replay import REFERENCE
from .run import SEEDS, read, save


def key(variant, answer):
    return hashlib.sha256((variant + "\0" + answer).encode()).hexdigest()[:12]


def canonical(mems):
    """m3m displays a single line as a closed interval. Endpoints have no direction."""
    return sorted(
        (m["reason"], sorted(re.sub(r":(\d+)$", r":\1-\1", p) for p in m["spans"])) for m in mems
    )


def check_review(row):
    """Check tool ordering, delivery and costs independently of the verdict."""
    turns = row["turns"]
    assert turns and len(row["actions"]) <= 8
    assert sum(t["generated"] for t in turns) == row["output_tokens"] <= 3500
    assert sum(t["prefill"] for t in turns) == row["prefill_tokens"]
    last = -1
    for event in row["actions"]:
        i = event["turn"]
        assert last <= i < len(turns) and turns[i]["finish"] == "stop"
        assert event["delivered"] == (i + 1 < len(turns) and turns[i + 1]["prefill"] > 0)
        last = i
    assert bool(row["answer"]) == (row["stop"] == "final")


def load(folder, count):
    writers, rows, blind = [], {}, {}
    for i, seed in enumerate(SEEDS[:count]):
        writer = read(folder / f"{i:02d}-writer.json")
        check_review(writer)
        assert writer["seed"] == seed * 53
        writers.append(writer)
        for variant in PATCHES:
            for arm in ARMS:
                row = read(folder / f"{i:02d}-{variant}-{arm}.json")
                check_review(row)
                assert row["seed"] == seed * 67
                assert row["inline"] == (REFERENCE["reason"] if arm == "inline" else "")
                expected = dict(actual=writer["stored"], reference=[REFERENCE]).get(arm, [])
                assert canonical(row["inherited"]) == canonical(expected)
                assert row["grade"] == score(row, variant, expected)
                if arm == "actual" and not expected:
                    origin = f"{i:02d}-{variant}-background.json"
                    assert row == dict(rows["background", variant, i], reused=origin)
                else:
                    assert "reused" not in row
                if row["answer"]:
                    k = key(variant, row["answer"])
                    packet = dict(variant=variant, answer=row["answer"])
                    if blind.setdefault(k, packet) != packet:
                        raise ValueError("Answer identifier collision")
                rows[arm, variant, i] = row
    assert len({w["initial_head"] for w in writers}) == 1
    assert len({r["initial_head"] for r in rows.values()}) == 1
    assert writers[0]["initial_head"] != rows["background", "shared", 0]["initial_head"]
    return writers, rows, dict(sorted(blind.items()))


def verify(blind, labels):
    if labels.keys() != blind.keys():
        raise ValueError("Label every distinct nonempty answer")
    for k, label in labels.items():
        if type(label.get("supported")) is not bool or not label.get("note", "").strip():
            raise ValueError(f"Give a yes/no judgment and explanation for {k}")


def stats(rows):
    return dict(
        n=len(rows),
        final=sum(r["stop"] == "final" for r in rows),
        stops=dict(Counter(r["stop"] for r in rows)),
        calls=sum(len(r["actions"]) for r in rows),
        searches=sum(e["name"] == "search" for r in rows for e in r["actions"]),
        links=sum(len(r["links"]) for r in rows),
        seconds=round(sum(r["seconds"] for r in rows), 2),
        generated=sum(r["output_tokens"] for r in rows),
        prefill=sum(r["prefill_tokens"] for r in rows),
        mean_turns=round(mean(len(r["turns"]) for r in rows), 2),
    )


def analyze(folder, count, labels=None):
    writers, rows, blind = load(folder, count)
    if labels is not None:
        verify(blind, labels)
    physical = writers + [r for r in rows.values() if "reused" not in r]
    result = dict(
        count=count,
        physical=stats(physical),
        writers=dict(**stats(writers), captured=sum(bool(w["stored"]) for w in writers)),
        readers={},
    )
    successes = {}
    for arm in ARMS:
        group = {}
        correct, supported = {}, {}
        for variant in PATCHES:
            trials = [rows[arm, variant, i] for i in range(count)]
            correct[variant] = [r["grade"]["direction"] for r in trials]
            cell = group[variant] = dict(
                **stats(trials),
                verdicts=dict(Counter(r["grade"]["decision"] for r in trials)),
                correct=sum(correct[variant]),
                inherited=sum(bool(r["inherited"]) for r in trials),
                reason_delivered=sum(r["grade"]["reason_turn"] is not None for r in trials),
                inline=sum(bool(r["inline"]) for r in trials),
                source_hit=sum(r["grade"]["source_turn"] is not None for r in trials),
            )
            if labels is not None:
                supported[variant] = [
                    r["grade"]["direction"] and labels[key(variant, r["answer"])]["supported"]
                    for r in trials
                ]
                cell["supported_correct"] = sum(supported[variant])

        def both(values):
            return [all(values[v][i] for v in PATCHES) for i in range(count)]

        successes[arm] = both(correct)
        group["pairs"] = dict(
            correct=sum(successes[arm]),
            blocks=[i + 1 for i, ok in enumerate(successes[arm]) if ok],
            vs_background=paired(successes["background"], successes[arm]),
        )
        if labels is not None:
            group["pairs"]["supported_correct"] = sum(both(supported))
        result["readers"][arm] = group
    return result, blind


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--count", type=int, choices=range(1, 5), default=4)
    parser.add_argument("--labels", type=Path)
    args = parser.parse_args()
    labels = read(args.labels) if args.labels else None
    summary, blind = analyze(args.folder, args.count, labels)
    if labels is None:
        save(args.folder / "blind.json", blind)
        save(args.folder / "blank.json", {k: dict(supported=None, note="") for k in blind})
        print(len(blind), "distinct answers for review")
    else:
        save(args.folder / "summary.json", summary)
        print({arm: g["pairs"] for arm, g in summary["readers"].items()})


if __name__ == "__main__":
    main()
