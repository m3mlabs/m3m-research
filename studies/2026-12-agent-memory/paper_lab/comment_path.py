"""Keep the readings of ordinary returns separate from all new grades and patches."""

import argparse
from pathlib import Path

from review.available import gaps, ratings_by_id

from .evidence_gaps import export
from .ticket_scopes import export as scopes
from .unmarked import PAIR, distinct, schedule
from .unmarked_results import observed


def prepare(parent, partial=False):
    entries = list(schedule())
    expected = [(q["id"], a) for _, q in entries for a in distinct(q)]
    physical = [x for x, _ in observed(parent)]
    assert len(expected) == 446
    assert [(x["id"], x["arm"]) for x in physical] == expected[: len(physical)]
    assert partial or len(physical) == len(expected)
    cases = ratings_by_id()
    todo = gaps(physical, cases, PAIR)
    export(parent, [item for item, _ in entries], cases, todo, stem="comment", runs="unmarked")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["prepare", "cases"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    root = args.root.resolve()
    if not __debug__:
        raise SystemExit("Checks required")
    if args.stage == "prepare":
        prepare(root, args.partial)
    else:
        scopes(root, "unmarked")
