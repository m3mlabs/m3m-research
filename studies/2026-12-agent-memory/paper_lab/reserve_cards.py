"""Prepare two masked reading orders without consulting any retrieval results."""

import argparse
from collections import defaultdict
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER, sha
from review.complete_labels import reserved

from .backrefs import card, entries
from .reference_cards import excerpts
from .score import lines, stable


def sheet(c, i, width):
    ident = (f"#{c['number']} " if c["number"] else "") + c["earlier"][: max(c["shortest"], 8)]
    parts = [f"{i} {c['project'].split('/')[-1]} {ident[:26]}"]
    for side, body in [
        ("a", excerpts(c["before"], None, width)),
        ("b", excerpts(c["after"], c, width)),
    ]:
        parts.append(side + " " + " ".join(body.split()))
    return "\n".join(parts) + "\n"


def prepare(base):
    targets = reserved()
    need = defaultdict(set)
    for r in targets:
        need[r["project"]].update([r["earlier"], r["later"]])
    table = {}
    for name, repo, tip in repositories(RAW):
        if name not in need:
            continue
        keep = need.pop(name)
        for q, _, msg in entries(repo, tip):
            if q in keep:
                assert q not in table
                table[q] = msg
    assert not need
    tasks = [card(d, table) for d in targets]
    lines(base / "cards.jsonl", tasks)
    lines(
        PAPER / "reserve-inputs.jsonl",
        ({k: v for k, v in r.items() if k not in ("before", "after")} for r in tasks),
    )
    again = sorted(tasks, key=lambda x: sha("again|" + x["project"] + "|" + x["later"]))[:67]
    for tag, data in [("initial", tasks), ("repeat", again)]:
        for i, t in enumerate(data, 1):
            stable(base / "reading" / (tag + str(i) + ".txt"), sheet(t, i, 224))
    print(len(tasks), len(again))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    prepare(p.parse_args().root.resolve() / "shortlist")
