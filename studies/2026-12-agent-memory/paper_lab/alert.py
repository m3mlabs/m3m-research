"""Inspect review content with all route and preexisting label columns omitted."""

import argparse
from pathlib import Path

from review.alerts import LIST, P, labels, needed, read

from .coding import combine
from .content import load_one, prepare
from .path_review import sample
from .score import lines


def action(mode, ids, folder, start, size):
    if mode == "prepare":
        jobs = [
            dict(number=i, id=task, earlier=previous, source="trace")
            for i, (task, previous) in enumerate(needed()[-1], 1)
        ]
        prepare(folder, jobs, LIST)
        return
    if mode == "show":
        for i in ids:
            sample(load_one(folder, i, LIST), size)
        return
    rows = read(P / LIST)
    marks = labels("alerts")
    assert 1 <= start <= len(marks) + 1 <= len(rows) + 1
    _, refs = combine(marks[start - 1 :], rows[start - 1 : len(marks)], folder, LIST)
    print("Reviewed", len(marks), "of", len(rows), "citations verified", len(refs))
    if mode == "combine":
        assert start == 1 and len(marks) == len(rows)
        lines(P / "alert-evidence.jsonl", refs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "show", "progress", "combine"])
    parser.add_argument("ids", nargs="*", type=int)
    parser.add_argument("--folder", type=Path, default=P.parent.parent / "alert-docs")
    parser.add_argument("--size", type=int, default=1)
    parser.add_argument("--start", type=int, default=1)
    args = parser.parse_args()
    action(args.action, args.ids, args.folder, args.start, args.size)
