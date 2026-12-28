"""Keep the code and log evidence apart while reading the 69 missing sources."""

import argparse
import json
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER, sha
from review.statement_gaps import READINGS, inputs, order, wanted

from .claim_evidence import cut, message, snippet
from .score import lines


def build(root):
    mirrors = {name: repo for name, repo, _ in repositories(RAW)}
    select = wanted()
    cards = []
    for t, q, old, known in inputs(select):
        repo = mirrors[select[t][0]["project"]]
        body, code = cut(snippet(repo, q["parent"], f) for f in q["files"])
        logs, sources = cut(message(repo, v["head"], known, v["pos"]) for v in old)
        cards.append(dict(later=t, code=code, git=sources, first=body, second=logs))
    lines(root / "shortlist/gaps.jsonl", cards)
    lines(PAPER / "gap-views.jsonl", ({k: d[k] for k in ("later", "code", "git")} for d in cards))
    print(
        "Cards",
        len(cards),
        "characters",
        [sum(len(t) for d in cards for _, _, t in d[k]) for k in ("first", "second")],
    )


def show(root, kind, start, count):
    select = wanted()
    cards = {
        p["later"]: p
        for p in map(json.loads, (root / "shortlist/gaps.jsonl").read_text().splitlines())
    }
    for i, t in enumerate(order(select, kind), 1):
        if i < start or i >= start + count:
            continue
        c = cards[t]
        k = "first" if kind == "code" else "second"
        print(f"\n{i} |", select[t][1]["origin_note"])
        for seq, num, text in c[k]:
            if text.strip():
                print(f"{seq}.{num}", text.strip())
        if not c[k]:
            print("(empty)")
        for j, part in enumerate(c[kind], 1):
            data = "".join(s + "\n" for z, n, s in c[k] if z == j)[: part["seen"]]
            assert sha(data) == part["excerpt"]
        if any(part["seen"] < sum(n for _, n in part["sizes"]) for part in c[kind]):
            print("… clipped")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["build", *READINGS])
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--start", default=1, type=int)
    p.add_argument("--count", default=5, type=int)
    a = p.parse_args()
    if a.action == "build":
        build(a.root)
    else:
        show(a.root, a.action, a.start, a.count)
