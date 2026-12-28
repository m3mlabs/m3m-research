"""Within-history test of the information in an acceptance example."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from review.portfolios import read
from review.unit_frame import ARMS, N

from .ratification import P, logfile
from .ratify_trials import one
from .receipt_trial import generate
from .score import lines
from .unit_inputs import CHECKS, CONTROLS, inputs

CLOSE = datetime(2026, 12, 24, 17, 45, tzinfo=timezone.utc)


def run(parent, model):
    previous = logfile(parent / "receipts", "qwen", 1).parent
    assert len(list(previous.glob("*.json"))) == 5760
    assert len(list(read(CONTROLS))) == 8
    jobs = list(inputs())
    assert len(jobs) == N * len(ARMS)
    generate(parent, parent / "units", model, jobs, len(ARMS), CLOSE)


def grade(folder):
    jobs = list(inputs())
    tests = {x["id"]: x for x in read(CHECKS)}
    paths = sorted(logfile(folder, "qwen", 1).parent.glob("*.json"))
    assert 1 <= len(paths) <= N * len(ARMS)
    assert paths == [logfile(folder, "qwen", i + 1) for i in range(len(paths))]
    with ThreadPoolExecutor(max_workers=2) as pool:
        scored = pool.map(
            lambda x: one(folder, "qwen", x[0], tests[x[0]["id"]]), jobs[: len(paths)]
        )
        results = []
        for i, t in enumerate(scored, 1):
            results.append(t)
            if i % 144 == 0:
                print("Rechecked", i, flush=True)
    lines(P / "units-evidence.jsonl", results)
    print("Validated", len(results), "generations")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["run", "grade"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--model", type=Path)
    a = p.parse_args()
    root = a.root.resolve()
    if not __debug__:
        raise RuntimeError("Integrity checks required")
    if a.mode == "run":
        run(root, a.model)
    else:
        grade(root / "units")
