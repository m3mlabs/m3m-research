"""Post hoc reuse of the branch-transfer release checks after the file merge."""

import argparse
from pathlib import Path

from .continuity_gate import inspect
from .effects import DEST, data
from .merge import FRAME, inventory
from .score import table


def build(parent):
    jobs = {(s["id"], s["arm"]): s for s in data("merge-sessions")}
    reference = {r["id"]: r for r in data("original-checks")}
    scores = []
    for job, _, arm, folder in inventory(parent):
        k = job["id"]
        scores.append(inspect(FRAME[k], folder, jobs.pop((k, arm)), reference[k]))
    assert not jobs and len(scores) == 128
    table(DEST / "merge-gates.csv", scores)
    print(len(scores), "submissions graded twice")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    if not __debug__:
        raise SystemExit("Checks must be enabled")
    build(p.parse_args().root.resolve())
