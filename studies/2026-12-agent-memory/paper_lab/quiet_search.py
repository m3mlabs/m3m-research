"""Freeze the search-only clients, then collect after all review-time notes and ranks."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from memory_lab.backend import MAX_PREFILL
from review.portfolios import read
from review.quiet_frame import REPEATS, SIZE, allocation, display
from review.ratify_frame import signature, tag
from review.receipt_frame import ARMS, population, verify_display

from .packets import tokenizer
from .ratification import P, logfile
from .ratify_trials import one
from .receipt_inputs import CHECKS, CONTROLS, DOCS, PLAN
from .receipt_trial import generate
from .score import lines

ORDER = P / "quiet-plan.jsonl"
CLOSE = datetime(2026, 12, 25, 5, 20, tzinfo=timezone.utc)


def messages():
    docs = {d["id"]: d for d in read(DOCS)}
    for k, q in population().items():
        verify_display(q, docs[k])
    for row in allocation():
        task = display(docs[row["id"]], row)
        yield dict(row, request_hash=signature(task)), task


def prepare(model):
    tok = tokenizer(model)
    past = {(q["id"], q["arm"]): q for q in read(PLAN)}
    assert len(past) == len(ARMS) * len(population())
    queue = []
    for row, msgs in messages():
        s = tok.apply_chat_template(
            msgs, tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort="off"
        )
        item = dict(row, prompt=tag(s), tokens=len(tok.encode(s, add_special_tokens=False)))
        assert 0 < item["tokens"] < MAX_PREFILL
        if row["arm"] in REPEATS:
            old = past[row["id"], row["arm"].split("_")[1]]
            for k in ("request_hash", "prompt", "tokens", "domain", "seed", "display"):
                assert old[k] == item[k]
        queue.append(item)
    assert len(queue) == len(set(q["prompt"] for q in queue)) == SIZE
    lines(ORDER, queue)
    print("Prepared", len(queue), "inputs. Max tokens", max(q["tokens"] for q in queue))


def jobs():
    for planned, (row, task) in zip(read(ORDER), messages(), strict=True):
        assert all(planned[k] == v for k, v in row.items())
        yield planned, task


def run(parent, model, close=CLOSE):
    for where, n in (("authors", 3030), ("readers", 1236)):
        assert len(list((parent / "at-review" / where).glob("*.json"))) == n
    assert len(list(read(CONTROLS))) == 8
    order = list(jobs())
    assert len(order) == SIZE
    generate(parent, parent / "quiet", model, order, None, close)


def grade(base, partial):
    order = [q for q, _ in jobs()]
    tests = {q["id"]: dict(q, packets={}) for q in read(CHECKS)}
    for q in order:
        tests[q["id"]]["packets"][q["arm"]] = q["request_hash"]
    paths = sorted(logfile(base, "qwen", 1).parent.glob("*.json"))
    assert len(paths) == SIZE or (partial and len(paths) < SIZE)
    assert paths == [logfile(base, "qwen", k + 1) for k in range(len(paths))]
    results = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for i, item in enumerate(
            pool.map(lambda q: one(base, "qwen", q, tests[q["id"]]), order[: len(paths)]), 1
        ):
            results.append(item)
            if i % 288 == 0:
                print("Verified", i, flush=True)
    for chunk, rows in enumerate([results[: SIZE // 2], results[SIZE // 2 :]], 1):
        lines(P / f"quiet-evidence-{chunk}.jsonl", rows)
    print("Rechecked", len(results), "responses")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["prepare", "run", "grade"])
    p.add_argument("--model", type=Path)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--partial", action="store_true")
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("Integrity checks required")
    root = a.root.resolve()
    if a.mode == "prepare":
        prepare(a.model)
    elif a.mode == "run":
        run(root, a.model)
    else:
        grade(root / "quiet", a.partial)
