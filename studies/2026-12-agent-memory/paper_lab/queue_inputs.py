"""Freeze approval queues, handoff menus and release tasks for the three teams."""

import argparse
from pathlib import Path

from memory_lab.backend import MAX_PREFILL
from review.portfolios import read
from review.queue_frame import FOLDERS, HA, plans, reader, validate, writer
from review.ratify_frame import signature, tag
from review.receipt_frame import population

from .history import FIELDS
from .packets import tokenizer
from .queue_links import LINKS
from .ratification import P
from .ratify_trials import control
from .receipt_inputs import CHECKS as PRIOR
from .receipt_inputs import DOCS
from .score import get, lines
from .site_scores import tokens
from .slate_inputs import render
from .stress import job

CHECKS = P / "queue-checks.jsonl"
CONTROLS = P / "queue-controls.jsonl"
AUTHORS = P / "queue-authors.jsonl"
READERS = P / "queue-readers.jsonl"


def key(q, d, folder):
    # Keep all six input fields and use the original generated reports.
    info = d["groups"][folder]
    (changed,) = set(q["changed"]) & set(info["positions"])
    bits = q["bits"].copy()
    bits[changed] ^= 1
    inputs, truth = job(q)
    alt, earlier = job(dict(q, bits=bits))
    assert inputs == alt

    def trim(samples):
        return [{k: r[k] for k in info["keys"]} for r in samples]

    current, old = trim(truth), trim(earlier)
    assert sum(u != v for u, v in zip(current, old, strict=True)) >= 2
    return dict(
        id=q["id"],
        folder=folder,
        amended=FIELDS[q["domain"]][changed].key,
        inputs=inputs,
        original=current,
        after=old,
        packets={},
    )


def prepare(tok, item, prompt, write):
    s = render(tok, prompt)
    ids = tokens(tok, s)
    assert 0 < len(ids) <= MAX_PREFILL
    row = dict(item, prompt=tag(s), tokens=len(ids), request_hash=signature(prompt))
    if write:
        row["digits"] = list(range(16, 16 + len(item["order"])))
        assert all(tokens(tok, s + str(i)) == ids + [v] for i, v in enumerate(row["digits"], 1))
    return row, ids


def assemble(root, model, dry):
    data = {d["id"]: d for d in read(DOCS)}
    baseline = {d["id"]: d for d in read(PRIOR)}
    seed = population()
    _, wc, rc = plans()
    if dry:
        links = {k: get(root / "allocation/templates" / (k + ".json")) for k in list(seed)[:8]}
    else:
        links = {r["id"]: r for r in read(LINKS)}
        assert list(links) == list(seed)
    grades = {}
    for k, r in links.items():
        q = seed[k]
        validate(q, data[k], r, FIELDS[q["domain"]])
        for f in FOLDERS:
            t = key(q, r, f)
            if f == HA:
                assert all(
                    v == baseline[k][z] for z, v in t.items() if z not in ("packets", "folder")
                )
            grades[k, f] = t
    tok = tokenizer(model)
    for path, queue, make, is_writer in ((AUTHORS, wc, writer, True), (READERS, rc, reader, False)):
        out = []
        for item in queue:
            k = item["id"]
            if k not in links:
                continue
            task = make(item, data[k], links[k])
            rec, _ = prepare(tok, item, task, is_writer)
            if not is_writer:
                grades[k, item["arm"].split("-")[0]]["packets"][item["arm"]] = rec["request_hash"]
            out.append(rec)
        assert len({r["prompt"] for r in out}) == len({r["request_hash"] for r in out}) == len(out)
        if not dry:
            lines(path, out)
        print(path.name, len(out), max(v["tokens"] for v in out), flush=True)
    if not dry:
        lines(CHECKS, grades.values())


def inputs(authors, tok=None):
    path = AUTHORS if authors else READERS
    _, wc, rc = plans()
    func = writer if authors else reader
    data = {d["id"]: d for d in read(DOCS)}
    cache = {d["id"]: d for d in read(LINKS)}
    for item, row in zip(wc if authors else rc, read(path), strict=True):
        assert all(row[name] == v for name, v in item.items())
        k = item["id"]
        msg = func(item, data[k], cache[k])
        assert row["request_hash"] == signature(msg)
        if tok is None:
            yield row, msg
        else:
            full, ids = prepare(tok, item, msg, authors)
            assert full == row
            yield row, ids


def controls():
    assert len(list(inputs(True))) == 5120 and len(list(inputs(False))) == 4480
    seed = population()
    keys = list(read(CHECKS))
    assert len(keys) == 1920
    tests = []
    for row in keys[:24]:
        tests.append(dict(control(seed[row["id"]], row), folder=row["folder"]))
    lines(CONTROLS, tests)
    print("Checked", len(tests), "distinct suites", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["prepare", "controls", "dry"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Integrity checks required")
    if args.mode == "controls":
        controls()
    else:
        assemble(args.root.resolve(), args.model, args.mode == "dry")
