"""Extend masked reference cards to the next year after freezing all offers."""

import argparse
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER, YEAR_STOP, histories, identify, take

from .backrefs import card, collect
from .score import lines

STOP = 1798761600


def run(root):
    (root / "advance").mkdir(exist_ok=True)
    pairs, sparse, cache = [], [], {}
    for (name, repo, tip), old in zip(repositories(RAW), histories()):
        assert (old["project"], old["tip"]) == (name, tip)
        messages = {}
        events = collect(name, repo, tip, messages, YEAR_STOP, STOP)["events"]
        assert len(events) == len(old["events"])
        assert all(d[:3] == c[:3] for d, c in zip(events, old["events"]))
        matches = [[i, e[3], e[4]] for i, e in enumerate(events) if e[3] or e[4]]
        sparse.append(dict(project=name, tip=tip, matches=matches))
        found = list(identify(name, events, YEAR_STOP, STOP))
        pairs.extend(found)
        for r in found:
            for key in ("earlier", "later"):
                rev = r[key]
                cache[name, rev] = messages[rev]
    assert len(sparse) == 78
    lines(PAPER / "advance-references.jsonl", sparse)
    cards = [
        card(r, {r[x]: cache[r["project"], r[x]] for x in ("earlier", "later")})
        for r in take(pairs)
    ]
    lines(root / "advance/cards.jsonl", cards)
    lines(
        PAPER / "advance-inputs.jsonl",
        ({k: v for k, v in c.items() if k not in ("before", "after")} for c in cards),
    )
    print(len(sparse), "projects", len(pairs), "matches", len(cards), "masked readings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    run(parser.parse_args().root.resolve())
