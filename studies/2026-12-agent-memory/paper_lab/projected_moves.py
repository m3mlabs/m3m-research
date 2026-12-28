"""Diagnose every disagreement on shared records in the forward schedule."""

import argparse
import json
from functools import partial
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.move_sample import BINARY

from .address_case import P, run, screen
from .collect import sha, write
from .projected import admissible
from .score import get, lines


def replay(cli, mirror, name, source, target):
    one = partial(run, mirror, "advance", name, source, target, cli=cli, details=True)
    whole, part = (one([], mode=m) for m in ("full", "projected"))
    additions = {}
    refused = {}
    available = set()
    for cell in screen("advance", name):
        i = cell["pos"]
        if cell["tree"] == "checked":
            available.update(p for p, *_ in cell.get("spans", []))
        if i in (target - 1, target):
            base = whole[1 if i < target else 2]
            moves = {s["found"] for s in base["visible"] if s["found"]} - available
            additions[i] = sorted(s for s in moves if admissible(s))
            refused[i] = sorted(moves - set(additions[i]))
    assert len(additions) == 2
    more = one(additions, mode="extend") if any(additions.values()) else None
    report = dict(
        project=name,
        review=target,
        source=source,
        add={str(k): v for k, v in additions.items()},
        blocked={str(k): v for k, v in refused.items()},
        full=whole,
        projected=part,
        extend=more,
    )
    return report


def collect(cli, folder):
    assert sha(cli) == BINARY
    mirrors = {name: path.resolve() for name, path, _ in repositories(RAW)}
    schedule = json.loads((P / "projected-advance-review.json").read_text())["differences"]
    folder.mkdir(exist_ok=True)
    records = []
    for name, items in schedule.items():
        for target, key, source, prev, reduced in items:
            assert key == "alerts"
            file = folder / (name.replace("/", "__") + f"-{source}-{target}.json")
            if not file.exists():
                result = replay(cli, mirrors[name], name, source, target)
                write(file, result)
            result = get(file)
            records.append(result)
            tests = [result[x][-1] if result[x] else {} for x in ["full", "projected", "extend"]]
            print(
                name,
                source,
                target,
                bool(prev),
                bool(reduced),
                [x.get("returned") for x in tests],
                [x.get("unchanged") for x in tests],
                result["add"],
                result["blocked"],
                flush=True,
            )
    lines(P / "projected-moves.jsonl", records)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    collect(a.cli.resolve(), a.root)
