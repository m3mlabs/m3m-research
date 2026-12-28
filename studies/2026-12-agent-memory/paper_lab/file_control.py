"""Assemble a route-masked reading of the union of file search results."""

import argparse
from pathlib import Path

from replay_lab.sources import RAW
from review.file_control import FOLDER, LIST, RANKS, P, frame, key, labels, read

from .coding import combine
from .content import load_one, prepare
from .path_review import sample
from .ranking import index
from .score import lines, table


def create(folder, ranking):
    candidates, _, _, jobs = frame()
    first, second = index(RAW / "opening-rankings.jsonl"), index(ranking)
    public = index(P / "search.jsonl")
    known = {key(r): r for r in read(P / "inspection-ranks.csv")}
    rows = []
    for k, prev in sorted(candidates):
        ranks = {**first[k], **second[k]}
        assert public[k]["query"] == second[k]["query"]
        assert set(ranks["bm25"]) == set(ranks["combined"]) == set(ranks["code"])
        vals = {s: ranks[s].index(prev) + 1 for s in RANKS}
        if (k, prev) in known:
            assert all(int(known[k, prev][m]) == v for m, v in vals.items())
        rows.append(dict(id=k, earlier=prev, **vals))
    table(P / "control-ranks.csv", rows)
    seq = [dict(number=i, id=k, earlier=p, source="trace") for i, (k, p) in enumerate(jobs, 1)]
    prepare(folder, seq, LIST)


def verify(folder, start, final):
    briefs = read(P / LIST)
    marks = labels(FOLDER)
    assert 1 <= start <= len(marks) + 1 <= len(briefs) + 1
    if final:
        assert start == 1 and len(briefs) == len(marks)
    _, cites = combine(marks[start - 1 :], briefs[start - 1 : len(marks)], folder, LIST)
    print(
        len(marks),
        "of",
        len(briefs),
        "checked",
        len(marks) - start + 1,
        "cases with",
        len(cites),
        "anchors",
    )
    if final:
        lines(P / "control-evidence.jsonl", cites)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["prepare", "show", "verify", "finish"])
    p.add_argument("ids", type=int, nargs="*")
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--size", type=int, default=2)
    p.add_argument("--parent", type=Path, default=P.parent.parent)
    a = p.parse_args()
    folder = a.parent / "control-docs"
    if a.action == "prepare":
        create(folder, a.parent / "reranking.jsonl")
    if a.action == "show":
        for n in a.ids:
            sample(load_one(folder, n, LIST), a.size)
    if a.action in ("verify", "finish"):
        verify(folder, a.start, a.action == "finish")
