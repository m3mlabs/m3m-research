"""Construct or run the matched review-time alternative from exactly the same earlier inputs."""

import argparse
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from memory_lab.backend import LocalQwen, verify
from review.late_frame import allocation, frozen, request, views
from review.slate_design import VISIBLE, author, option, signature
from review.slate_orders import WEIGHTS, schedules
from review.verify import PAPER, records

from .collect import sha
from .packets import tag, tokenizer
from .score import get, lines
from .site_scores import tokens
from .slate_inputs import render
from .slate_trial import (
    author_file,
    choose,
    load_case,
    power,
    prepare,
    reader_file,
    shorten,
    write_once,
)

CLOSE = datetime(2026, 12, 25, 5, 10, tzinfo=timezone.utc)


def identify(job, j, ix, base, query, source, tok):
    body = request(job["project"], source, query)
    prompt = render(tok, body)
    assert len(tokens(tok, prompt)) <= 2304
    rec = allocation(job, j, ix, base)
    assert rec["previous"] == signature(author(job["project"], source))
    assert rec["query"] == tag(query)
    return body, dict(
        rec, author=signature(body), input=tag(prompt), tokens=len(tokens(tok, prompt))
    )


def preflight(folder, tok):
    queue, ix, base = schedules()
    plan = []
    dummy = " ".join(["note"] * VISIBLE)
    assert len(tokens(tok, dummy)) == VISIBLE
    largest = 0
    for job in queue:
        query, candidates = load_case(folder, ix, job)
        for j, rev in enumerate(job["order"]):
            _, item = identify(job, j, ix, base, query, candidates[rev], tok)
            plan.append(item)
        for trial in ("note0", "note1"):
            _, ids = prepare(tok, job, trial, query, candidates, dict.fromkeys(job["order"], dummy))
            largest = max(largest, len(ids))
    lines(PAPER / "late-plan.jsonl", plan)
    frozen()
    print(
        len(plan),
        "late summaries",
        max(v["tokens"] for v in plan),
        "max author",
        largest,
        "max dummy reader",
        flush=True,
    )


def author_path(folder, rec):
    return folder / "authors" / f"{rec['seq']:04d}-{rec['slot']}.json"


def run(model, early, folder, close=CLOSE):
    queue, ix, base, plan = frozen()
    for where in ("authors", "readers"):
        (folder / where).mkdir(exist_ok=True, parents=True)
    power()
    q = LocalQwen(model, effort="off")
    tok = q.tokenizer
    t = time.monotonic()
    count = 0
    for job in queue:
        seq = job["seq"]
        if (
            not author_path(folder, plan[5 * (seq - 1)]).exists()
            and datetime.now(timezone.utc) >= close
        ):
            print("Stopped before", seq, flush=True)
            return
        query, candidates = load_case(early, ix, job)
        notes = {}
        for j, rev in enumerate(job["order"]):
            msg, item = identify(job, j, ix, base, query, candidates[rev], tok)
            assert item == plan[5 * (seq - 1) + j]
            notes[rev] = write_once(q, author_path(folder, item), msg, item, item)
        path = reader_file(folder, seq, "note0")
        count += int(not path.exists())
        for code in views(job):
            repeat = code == "repeat"
            meta, ids = prepare(tok, job, "note0" if repeat else code, query, candidates, notes)
            choose(q, reader_file(folder, seq, code), meta, ids, repeat)
        if count and (count == 1 or seq % 5 == 0 or seq == len(queue)):
            print(
                "Case",
                seq,
                "of",
                len(queue),
                "mean",
                round((time.monotonic() - t) / count, 2),
                "GB",
                round(q.mx.get_peak_memory() / 1e9, 3),
                flush=True,
            )


def words(text):
    return {s for s in re.findall("[a-z0-9]+", text.lower()) if len(s) >= 3 and not s.isdigit()}


def collect(model, early, folder, partial):
    queue, ix, base, plan = frozen()
    tok = tokenizer(model)
    sealed = {r["head"]: r for r in records("slate-writes")}
    writings = []
    rankings = []
    done = False
    for job in queue:
        if done:
            break
        seq = job["seq"]
        query, candidates = load_case(early, ix, job)
        notes = {}
        for j, rev in enumerate(job["order"]):
            msg, p = identify(job, j, ix, base, query, candidates[rev], tok)
            assert p == plan[5 * (seq - 1) + j]
            path = author_path(folder, p)
            if not path.exists():
                done = True
                break
            d = get(path)
            assert d["weights"] == WEIGHTS and d["plan"] == p
            note, cut = shorten(tok, d["raw"])
            notes[rev] = note
            shown = option(candidates[rev], "note", note)
            prior = author_file(early, rev)
            assert sha(prior) == sealed[rev]["receipt"]
            before = shorten(tok, get(prior)["raw"])[0]
            assert tag(before) == sealed[rev]["note"]
            unseen = words(query) - words(author(job["project"], candidates[rev])[1]["content"])
            repeated = words(note) & unseen
            matched = words(before) & unseen
            writings.append(
                dict(
                    plan=signature(p),
                    head=rev,
                    id=job["id"],
                    receipt=sha(path),
                    response=tag(d["raw"]),
                    started=d["started"],
                    metrics=d["metrics"],
                    cut=cut,
                    shown=tag(shown),
                    length=len(tokens(tok, shown)),
                    note=tag(note),
                    visible=len(tokens(tok, note)),
                    words=len(note.split()),
                    earlier=tag(before),
                    distinct=len(unseen),
                    new=len(repeated),
                    previous=len(matched),
                    common=len(matched & repeated),
                    new_hash=signature(sorted(repeated)),
                    previous_hash=signature(sorted(matched)),
                )
            )
        if done:
            break
        for code in views(job):
            path = reader_file(folder, seq, code)
            if not path.exists():
                done = True
                break
            repeat = code == "repeat"
            meta, _ = prepare(tok, job, "note0" if repeat else code, query, candidates, notes)
            r = get(path)
            assert r["meta"] == meta and r["repeat"] == repeat
            rankings.append(dict(r, receipt=sha(path), response=signature(r["result"])))
    assert len(writings) == len(list((folder / "authors").glob("*.json")))
    assert len(rankings) == len(list((folder / "readers").glob("*.json")))
    assert partial or (len(writings) == 3030 and len(rankings) == 1236)
    lines(PAPER / "late-writes.jsonl", writings)
    lines(PAPER / "late-reads.jsonl", rankings)
    print(len(writings), "new summaries and", len(rankings), "reads verified from source")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["plan", "run", "collect"])
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--partial", action="store_true")
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("Integrity checks required")
    assert verify(a.model) == WEIGHTS == get(a.root / "real/preflight.json")["weights"]
    first = a.root.resolve() / "shortlist"
    later = a.root.resolve() / "at-review"
    if a.mode == "plan":
        preflight(first, tokenizer(a.model))
    elif a.mode == "run":
        run(a.model, first, later)
    else:
        collect(a.model, first, later, a.partial)
