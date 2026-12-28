"""Present eligible archival sources without surfacing route or performance columns."""

import argparse
from pathlib import Path

from replay_lab.sources import RAW
from review.inspection import LIST, RANKS, P, frame, labels, read

from .coding import combine
from .content import load_one, prepare
from .path_review import sample
from .ranking import index
from .score import lines, table


def create(folder, ranking):
    options, _, _, _, todo = frame()
    a = index(RAW / "opening-rankings.jsonl")
    b = index(ranking)
    published = index(P / "search.jsonl")
    assert len(a) == len(b) == 2168 and a.keys() == b.keys()
    rows = []
    for new, old in sorted(options):
        ranks = {**a[new], **b[new]}
        assert published[new]["query"] == b[new]["query"]
        assert set(ranks["bm25"]) == set(ranks["combined"]) == set(ranks["code"])
        position = {method: ranks[method].index(old) + 1 for method in RANKS}
        rows.append(dict(id=new, earlier=old, **position))
    table(P / "inspection-ranks.csv", rows)
    jobs = [dict(id=k, earlier=q, number=i, source="trace") for i, (k, q) in enumerate(todo, 1)]
    prepare(folder, jobs, LIST)


def check(folder, start, final):
    rows = read(P / LIST)
    ratings = labels("inspection-ratings")
    assert 1 <= start <= len(ratings) + 1 <= len(rows) + 1
    if final:
        assert start == 1 and len(ratings) == len(rows)
    _, refs = combine(ratings[start - 1 :], rows[start - 1 : len(ratings)], folder, LIST)
    print("Through", len(ratings), "checked", len(ratings) - start + 1, "citations", len(refs))
    if final:
        lines(P / "inspection-evidence.jsonl", refs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "show", "progress", "combine"])
    parser.add_argument("ids", nargs="*", type=int)
    temp = P.parent.parent
    parser.add_argument("--folder", type=Path, default=temp / "inspection-docs")
    parser.add_argument("--ranking", type=Path, default=temp / "reranking.jsonl")
    parser.add_argument("--size", type=int, default=1)
    parser.add_argument("--start", type=int, default=1)
    args = parser.parse_args()
    if args.action == "prepare":
        create(args.folder, args.ranking)
    elif args.action == "show":
        for no in args.ids:
            sample(load_one(args.folder, no, LIST), args.size)
    else:
        check(args.folder, args.start, args.action == "combine")
