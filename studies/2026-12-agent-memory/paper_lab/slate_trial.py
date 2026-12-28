"""Local, text-only implementation of the paired five-way retrieval comparison."""

import argparse
import time
from datetime import datetime, timezone
from pathlib import Path

from memory_lab.backend import MAX_PREFILL, LocalQwen, verify
from review.slate_design import CAP, DIGITS, VISIBLE, author, option, reviewer, signature
from review.slate_orders import WEIGHTS, schedules

from .collect import write
from .packets import tag, tokenizer
from .prospective import visible
from .score import get
from .site_scores import next_logits, on_mains, probabilities, tokens
from .slate_inputs import compact, render

CLOSE = datetime(2026, 12, 24, 17, 45, tzinfo=timezone.utc)
SUBSET = [16, 17, 18, 19, 20]


def power():
    if not on_mains():
        raise RuntimeError("Pause local inference until AC power is restored")


def pieces(root, rec, role):
    f = root / "texts" / (rec["head"] + ".json")
    row = get(f)
    assert row["receipt"] == rec
    for name, item in rec["pieces"].items():
        assert tag(row["pieces"][name]) == item["digest"]
    if role == "query":
        return row["pieces"]["query"]
    assert role == "source"
    return {name: row["pieces"][name] for name in ("title", "paths", "message", "patch", "excerpt")}


def load_case(root, ix, job):
    query = pieces(root, ix[job["id"]], "query")
    candidates = {}
    for rev in job["order"]:
        rec = ix[rev]
        assert rec["project"] == job["project"]
        source = pieces(root, rec, "source")
        body = author(rec["project"], source)
        assert rec["author"] == signature(body)
        candidates[rev] = source
    return query, candidates


def prepare(tok, job, trial, query, candidates, notes):
    order = job["order"]
    kind = trial[:-1]
    assert trial in job["trials"]
    if trial[-1] == "1":
        order = order[::-1]
    choices = [option(candidates[rev], kind, notes[rev]) for rev in order]
    msgs = reviewer(job["project"], query, choices)
    s = render(tok, msgs)
    ids = tokens(tok, s)
    assert 0 < len(ids) <= MAX_PREFILL
    assert all(tokens(tok, s + digit) == ids + [token] for digit, token in zip(DIGITS, SUBSET))
    meta = dict(
        seq=job["seq"],
        id=job["id"],
        trial=trial,
        order=order,
        lengths=[len(tokens(tok, v)) for v in choices],
        options=[tag(v) for v in choices],
        input=tag(s),
        request=signature(msgs),
        tokens=len(ids),
        digits=SUBSET,
        weights=WEIGHTS,
    )
    return meta, ids


def text_check(root, tok, queue, ix):
    assert [tokens(tok, d) for d in DIGITS] == [[i] for i in SUBSET]
    # A long dummy in the most expensive arm checks headroom without any observed author output.
    dummy = " ".join(["note"] * VISIBLE)
    assert len(tokens(tok, dummy)) == VISIBLE
    checked = set()
    peak = 0
    for job in queue:
        query, candidates = load_case(root, ix, job)
        notes = dict.fromkeys(candidates, dummy)
        for rev, item in candidates.items():
            if rev in checked:
                continue
            checked.add(rev)
            body = author(job["project"], item)
            s = render(tok, body)
            assert (tag(s), len(tokens(tok, s))) == (ix[rev]["input"], ix[rev]["tokens"])
            assert (
                compact(tok, "\n".join(v for v in (item["message"], item["patch"]) if v), VISIBLE)[
                    0
                ]
                == item["excerpt"]
            )
        _, ids = prepare(tok, job, "both0", query, candidates, notes)
        peak = max(peak, len(ids))
    print("Tested", len(checked), "authors and", len(queue), "long lists, max tokens", peak)


def author_file(root, rev):
    return root / "authors" / (rev + ".json")


def reader_file(root, seq, trial):
    return root / "readers" / f"{seq:04d}-{trial}.json"


def shorten(tok, raw):
    return compact(tok, visible(raw), VISIBLE)


def write_once(q, path, task, rec, plan):
    assert signature(task) == rec["author"]
    if not path.exists():
        power()
        started = time.time()
        raw, metrics = q.complete(None, task, [], plan["seed"], CAP)
        assert metrics["finish"] in ("stop", "token_cap")
        write(path, dict(plan=plan, weights=WEIGHTS, started=started, raw=raw, metrics=metrics))
    saved = get(path)
    assert saved["plan"] == plan and saved["weights"] == WEIGHTS
    m = saved["metrics"]
    assert m["input_hash"] == rec["input"] and m["prompt"] == m["prefill"] == rec["tokens"]
    assert 0 < m["generated"] <= CAP
    return shorten(q.tokenizer, saved["raw"])[0]


def choose(q, path, meta, ids, repeat):
    if not path.exists():
        power()
        started = time.time()
        logits = next_logits(q, q.new_cache(), ids)
        result = probabilities(q, logits, SUBSET)
        write(
            path,
            dict(
                meta=meta,
                repeat=repeat,
                started=started,
                result=result,
                elapsed=round(time.time() - started, 4),
            ),
        )
    info = get(path)
    assert info["meta"] == meta and info["repeat"] == repeat


def trials(job):
    return job["trials"] + (["repeat"] if job["repeat"] else [])


def run(model, root, queue, ix, writers):
    for sub in ("authors", "readers"):
        (root / sub).mkdir(exist_ok=True)
    power()
    q = LocalQwen(model, effort="off")
    start = time.monotonic()
    n = 0
    for job in queue:
        serial = job["seq"]
        if datetime.now(timezone.utc) >= CLOSE:
            print("Closed before assignment", serial)
            break
        query, candidates = load_case(root, ix, job)
        notes = {}
        for rev, item in candidates.items():
            task = author(job["project"], item)
            notes[rev] = write_once(q, author_file(root, rev), task, ix[rev], writers[rev])
        for code in trials(job):
            path = reader_file(root, serial, code)
            repeat = code == "repeat"
            trial = job["repeat"] if repeat else code
            meta, ids = prepare(q.tokenizer, job, trial, query, candidates, notes)
            choose(q, path, meta, ids, repeat)
        n += 1
        if n <= 3 or serial % 5 == 0 or serial == len(queue):
            print(
                "List",
                serial,
                "of",
                len(queue),
                "notes",
                len(list((root / "authors").glob("*.json"))),
                "mean seconds",
                round((time.monotonic() - start) / n, 2),
                "GB peak",
                round(q.mx.get_peak_memory() / 1e9, 3),
                flush=True,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("test", "run"))
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    assert verify(a.model) == WEIGHTS == get(a.root / "real/preflight.json")["weights"]
    design = schedules()
    if a.mode == "test":
        text_check(a.root / "shortlist", tokenizer(a.model), *design[:2])
    else:
        run(a.model, a.root / "shortlist", *design)
