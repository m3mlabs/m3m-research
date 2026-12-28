"""Continue an incomplete stream only within the fixed second window on AC."""

import argparse
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from memory_lab.backend import verify
from review.local_window import LOCK, PATHS, continuation, files, read_lock
from review.portfolios import read
from review.slate_orders import WEIGHTS

from . import at_review, queue_trial, quiet_search
from .score import get
from .site_scores import on_mains


def main(args):
    if not __debug__ or not on_mains():
        raise RuntimeError("Requires external power and integrity checks")
    root = args.root.resolve()
    phase = args.phase
    if phase == "review":
        phase = (
            "late_reader"
            if len(files(root, "late_writer")) == PATHS["late_writer"][1]
            else "late_writer"
        )
    close = continuation(root, phase)

    def git(*a):
        return subprocess.check_output(["git", "-C", str(args.repository), *a])

    rel = "paper/first-window.json"
    assert git("show", "HEAD:" + rel) == LOCK.read_bytes()
    stamp = int(git("log", "-1", "--format=%ct", "--", rel))
    assert (
        datetime.fromisoformat(read_lock(LOCK)["at"]).timestamp()
        <= stamp
        <= datetime.now(timezone.utc).timestamp()
    )
    assert verify(args.model) == WEIGHTS == get(root / "real/preflight.json")["weights"]
    assert on_mains()
    if phase in ("queue_writer", "queue_reader"):
        assert len(list(read(queue_trial.CONTROLS))) == 24
        if phase == "queue_writer":
            queue_trial.authors(args.model, root / "allocation", close)
        else:
            queue_trial.release(root, args.model, root / "allocation", close)
    elif phase.startswith("late_"):
        at_review.run(args.model, root / "shortlist", root / "at-review", close)
    else:
        assert phase == "quiet"
        quiet_search.run(root, args.model, close)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=("queue_writer", "queue_reader", "review", "quiet"))
    for key in ("model", "root", "repository"):
        p.add_argument("--" + key, required=True, type=Path)
    main(p.parse_args())
