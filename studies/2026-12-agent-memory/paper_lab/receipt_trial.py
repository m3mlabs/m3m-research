"""Run after shortlist collection. Preserve complete nine-way assignments before grading."""

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from memory_lab.backend import LocalQwen, verify
from review.portfolios import read
from review.receipt_frame import ARMS, N

from .collect import write
from .ratification import P, local, logfile
from .ratify_trials import one
from .receipt_inputs import CHECKS, CONTROLS, inputs
from .score import get, lines
from .site_scores import on_mains

CLOSE = datetime(2026, 12, 24, 17, 10, tzinfo=timezone.utc)
WIDTH = len(ARMS)
SIZE = N * WIDTH


def generate(root, base, model, jobs, width, close):
    total = len(jobs)
    if width is not None:
        assert total % width == 0
    assert on_mains() and verify(model) == get(root / "real/preflight.json")["weights"]
    prior = len(list(logfile(base, "qwen", 1).parent.glob("*.json")))
    assert prior <= total
    for index in range(prior):
        q = jobs[index][0]
        obj = get(logfile(base, "qwen", index + 1))
        assert obj["assignment"] == q and q["request_hash"] == obj["request_hash"]
    print("Verified prefix", prior, flush=True)
    if prior == total:
        return
    engine = LocalQwen(model, effort="off")
    start = time.monotonic()
    logfile(base, "qwen", 1).parent.mkdir(exist_ok=True, parents=True)
    for index, (row, task) in enumerate(jobs[prior:], prior + 1):
        assert row["seq"] == index
        first = index == 1 or jobs[index - 2][0]["id"] != row["id"]
        if width is not None:
            assert first == (index % width == 1)
        if first and datetime.now(timezone.utc) >= close:
            print("Stopped before a new group", index, flush=True)
            return
        f = logfile(base, "qwen", index)
        assert not f.exists()
        if not on_mains():
            raise RuntimeError("AC interruption before response")
        when = time.time()
        response = local(engine, row, task)
        assert response["request_hash"] == row["request_hash"]
        m = response["metrics"]
        assert m["reason_tokens"] == 0 and m["prefill"] == m["prompt"] == row["tokens"]
        write(f, dict(response, assignment=row, started=when, elapsed=round(time.time() - when, 5)))
        if index == prior + 1 or index % 36 == 0:
            print(
                "Local",
                index,
                "of",
                total,
                "mean",
                round((time.monotonic() - start) / (index - prior), 3),
                "peak",
                round(engine.mx.get_peak_memory() / 1e9, 3),
                flush=True,
            )


def run(root, base, model):
    assert len(list(read(CONTROLS))) == 8
    assert len(list((root / "shortlist/readers").glob("*.json"))) == 4872
    assert len(list((root / "shortlist/authors").glob("*.json"))) == 2409
    jobs = list(inputs())
    assert len(jobs) == SIZE
    generate(root, base, model, jobs, WIDTH, CLOSE)


def grade(base, partial):
    runs = sorted(logfile(base, "qwen", 1).parent.glob("*.json"))
    tests = {z["id"]: z for z in read(CHECKS)}
    assignment = [row for row, _ in inputs()]
    choices = []
    for i, f in enumerate(runs, 1):
        assert f == logfile(base, "qwen", i)
        choices.append(assignment[i - 1])
    assert 0 < len(choices) <= SIZE
    with ThreadPoolExecutor(max_workers=2) as pool:
        items = []
        for i, rec in enumerate(
            pool.map(lambda q: one(base, "qwen", q, tests[q["id"]]), choices), 1
        ):
            items.append(rec)
            if i % 288 == 0:
                print("Checked", i, flush=True)
    if not partial:
        for j in range(2):
            entries = [d for d in items if (d["seq"] > SIZE // 2) == bool(j)]
            if entries:
                lines(P / f"receipts-evidence-{j + 1}.jsonl", entries)
    print("Verified", len(items), "receipts", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["run", "grade"])
    p.add_argument("--model", type=Path)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--partial", action="store_true")
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("Integrity checks required")
    parent = a.root.resolve()
    base = parent / "receipts"
    if a.action == "run":
        run(parent, base, a.model)
    else:
        grade(base, a.partial)
