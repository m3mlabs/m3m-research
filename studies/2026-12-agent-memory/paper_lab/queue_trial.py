"""Read-only local ranking of handoffs, followed by restricted release generations."""

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from memory_lab.backend import LocalQwen, verify
from review.portfolios import read
from review.slate_orders import WEIGHTS

from .collect import sha, write
from .queue_inputs import CHECKS, CONTROLS, P, inputs
from .ratification import logfile
from .ratify_trials import one
from .receipt_trial import generate
from .score import get, lines
from .site_scores import next_logits, on_mains, probabilities

CLOSE = datetime(2026, 12, 25, 4, 30, tzinfo=timezone.utc)


def choose(engine, ids, digits):
    if not on_mains():
        raise RuntimeError("Resume local inference on AC")
    start = time.time()
    picked = probabilities(engine, next_logits(engine, engine.new_cache(), ids), digits)
    return dict(result=picked, started=start, elapsed=round(time.time() - start, 6))


def authors(model, base, close=CLOSE):
    folder = base / "authors"
    folder.mkdir(parents=True, exist_ok=True)
    previous = len(list(folder.glob("*.json")))
    assert previous <= 5120
    engine = LocalQwen(model, effort="off")
    start = time.monotonic()
    generated = 0
    for q, ids in inputs(True, engine.tokenizer):
        i = q["seq"]
        path = folder / f"{i:04d}.json"
        if not path.exists():
            assert i == previous + generated + 1
            if i % 8 == 1 and datetime.now(timezone.utc) >= close:
                print("Stopped before new history", q["id"], flush=True)
                break
            first = choose(engine, ids, q["digits"])
            again = choose(engine, ids, q["digits"]) if q["repeat"] else None
            write(path, dict(assignment=q, weights=WEIGHTS, first=first, again=again))
            generated += 1
        r = get(path)
        assert r["assignment"] == q and bool(r["again"]) == q["repeat"] and r["weights"] == WEIGHTS
        if generated and (generated == 1 or i % 80 == 0):
            print(
                "Writer",
                i,
                "of",
                5120,
                "mean",
                round((time.monotonic() - start) / generated, 3),
                "GB",
                round(engine.mx.get_peak_memory() / 1e9, 3),
                flush=True,
            )


def release(root, model, base, close=CLOSE):
    if len(list((base / "authors").glob("*.json"))) < 5120:
        assert datetime.now(timezone.utc) >= close
        return
    tasks = list(inputs(False))
    assert len(tasks) == 4480
    generate(root, base, model, tasks, 7, close)


def grade(base, partial):
    writers = sorted((base / "authors").glob("*.json"))
    readers = sorted(logfile(base, "qwen", 1).parent.glob("*.json"))
    if not partial:
        assert (len(writers), len(readers)) == (5120, 4480)
    logs = []
    for i, path in enumerate(writers, 1):
        assert path.name == f"{i:04d}.json"
        w = get(path)
        assert w["assignment"]["seq"] == i and w["weights"] == WEIGHTS
        logs.append(dict(w, receipt=sha(path)))
    lines(P / "queue-choices.jsonl", logs)
    suites = {(r["id"], r["folder"]): r for r in read(CHECKS)}
    tasks = list(inputs(False))
    assert len(readers) <= len(tasks) == 4480

    def evaluate(pair):
        r = pair[0]
        tests = suites[r["id"], r["arm"].split("-")[0]]
        return one(base, "qwen", r, tests)

    batch = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i, v in enumerate(pool.map(evaluate, tasks[: len(readers)]), 1):
            assert readers[i - 1] == logfile(base, "qwen", i)
            batch.append(v)
            if i % 224 == 0:
                print("Checked", i, flush=True)
    for i in range(2):
        lines(P / f"queue-evidence-{i + 1}.jsonl", batch[i * 2240 : (i + 1) * 2240])
    print("Writers", len(logs), "readers", len(batch), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["authors", "readers", "grade"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--partial", action="store_true")
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("Integrity checks required")
    root = a.root.resolve()
    target = root / "allocation"
    if a.mode == "grade":
        grade(target, a.partial)
    else:
        assert len(list(read(CONTROLS))) == 24 and on_mains()
        assert verify(a.model) == WEIGHTS == get(root / "real/preflight.json")["weights"]
        if a.mode == "authors":
            authors(a.model, target)
        else:
            release(root, a.model, target)
