"""Retokenize each actual prompt and separate masked content readings from reader ranks."""

import argparse
import json
import re
from pathlib import Path

from memory_lab.backend import verify
from review.citation_frame import PAPER, SHA, histories
from review.slate_design import CAP, author, common, option, signature
from review.slate_orders import WEIGHTS, schedules
from review.slate_support import NAMES, form, order, ratings, roster
from review.verify import records

from .collect import sha
from .packets import tag, tokenizer
from .score import get, lines
from .site_scores import tokens
from .slate_inputs import render
from .slate_trial import author_file, load_case, pieces, prepare, reader_file, shorten, trials


def fold(root, tok, rev, rec, plan):
    item = pieces(root, rec, "source")
    task = author(rec["project"], item)
    s = render(tok, task)
    assert rec["head"] == rev and rec["input"] == tag(s)
    assert signature(task) == rec["author"] and len(tokens(tok, s)) == rec["tokens"]
    for k, text in item.items():
        assert len(tokens(tok, text)) == rec["pieces"][k]["tokens"]
    path = author_file(root, rev)
    r = get(path)
    assert r["plan"] == plan and r["weights"] == WEIGHTS
    m = r["metrics"]
    assert m["input_hash"] == rec["input"] and m["prefill"] == m["prompt"] == rec["tokens"]
    assert 0 < m["generated"] <= CAP and m["reason_tokens"] == 0
    assert m["finish"] in ("stop", "token_cap")
    note, cut = shorten(tok, r["raw"])
    stored = dict(
        head=rev,
        plan=signature(plan),
        receipt=sha(path),
        response=tag(r["raw"]),
        started=r["started"],
        metrics=m,
        note=tag(note),
        chars=len(note),
        words=len(note.split()),
        visible=len(tokens(tok, note)),
        cut=cut,
        forms={
            label: dict(digest=tag(body), tokens=len(tokens(tok, body)))
            for label in ("header", "excerpt", "source", "note", "both")
            for body in [common(item) if label == "header" else option(item, label, note)]
        },
    )
    return stored, item, note


def writers(root, tok, ix, plans):
    claims = roster()
    views = {}
    summaries = []
    notes = {}
    present = {p.stem for p in (root / "authors").glob("*.json")}
    assert present == set(plans)
    for rev, plan in plans.items():
        row, item, note = fold(root, tok, rev, ix[rev], plan)
        summaries.append(row)
        notes[rev] = note
        if rev in claims:
            for kind in ("header", "excerpt", "source", "note"):
                body = common(item) if kind == "header" else option(item, kind, note)
                assert row["forms"][kind]["digest"] == tag(body)
                views[rev, kind] = body
    cards = []
    for i, (rev, kind) in enumerate(order(claims, "support"), 1):
        cards.append(
            dict(
                head=rev,
                kind=kind,
                pos=i,
                claim=tag(claims[rev]["origin_note"]),
                **form(views[rev, kind]),
            )
        )
    lines(PAPER / "slate-views.jsonl", cards)
    for phase in NAMES:
        blind = [
            dict(claim=claims[k]["origin_note"], text=views[k, kind])
            for k, kind in order(claims, phase)
        ]
        lines(root / (phase + ".jsonl"), blind)
    lines(PAPER / "slate-writes.jsonl", summaries)
    print("Retokenized", len(summaries), "writers and prepared", len(cards), "views")
    return notes


def recognition(s, query, catalog):
    earlier = s["older"]
    c = s["candidates"][s["original"] - 1]
    rev, _, owned = catalog[s["project"]][c["pos"]][:3]
    assert rev == earlier == c["head"] and (not s["number"] or s["number"] in owned)
    markers = {int(k) for k in re.findall(r"(?:#|/(?:issues|pull)/)([1-9]\d{0,9})\b", query, re.I)}
    matches = [m[1].lower() for m in SHA.finditer(query) if rev.startswith(m[1].lower())]
    return dict(
        query=tag(query),
        numbers=sorted(markers.intersection(owned)),
        prefix=max(map(len, matches), default=0),
    )


def readers(root, tok, queue, ix, notes):
    ratings()  # joining is allowed only after both masked passes have been sealed
    catalog = {k["project"]: k["events"] for k in histories()}
    slates = {s["id"]: s for s in records("slates")}
    schedule = {reader_file(root, job["seq"], code) for job in queue for code in trials(job)}
    assert set((root / "readers").glob("*.json")) == schedule and len(schedule) == 4872
    rows = []
    for job in queue:
        query, candidates = load_case(root, ix, job)
        key = job["id"]
        q = recognition(slates[key], query, catalog)
        assert len(tokens(tok, query)) == ix[key]["pieces"]["query"]["tokens"]
        for code in trials(job):
            p = reader_file(root, job["seq"], code)
            sample = get(p)
            repeat = code == "repeat"
            trial = job["repeat"] if repeat else code
            meta, _ = prepare(tok, job, trial, query, candidates, notes)
            assert sample["repeat"] == repeat and sample["meta"] == meta
            rows.append(
                dict(**sample, receipt=sha(p), response=signature(sample["result"]), marker=q)
            )
        if job["seq"] % 100 == 0:
            print("Rebuilt", job["seq"], "lists", flush=True)
    lines(PAPER / "slate-reads.jsonl", rows)
    print("Retokenized", len(rows), "reader computations")


def present(root, phase, begin, count):
    assert phase in NAMES
    body = (root / (phase + ".jsonl")).read_text().splitlines()
    assert len(body) == (1372 if phase == "support" else 138)
    for pos, line in enumerate(body, 1):
        if begin <= pos < begin + count:
            d = json.loads(line)
            print("\n", pos, " | ", d["claim"], sep="")
            for n, s in enumerate(d["text"].split("\n"), 1):
                if s.strip():
                    print(n, s.strip())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["writers", "readers", *NAMES])
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--count", type=int, default=8)
    a = p.parse_args()
    root = a.root.resolve() / "shortlist"
    if a.stage in NAMES:
        present(root, a.stage, a.start, a.count)
    else:
        assert a.model and verify(a.model) == WEIGHTS
        queue, ix, plans = schedules()
        tok = tokenizer(a.model)
        notes = writers(root, tok, ix, plans)
        if a.stage == "readers":
            readers(root, tok, queue, ix, notes)
