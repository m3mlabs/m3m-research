"""Measure preceding discussions at the two historical cutoffs, without running a model."""

import argparse
import csv
from pathlib import Path

from replay_lab.audit import tokenizer
from replay_lab.availability import read_changes
from replay_lab.session import archive, at_assignment, fingerprint
from replay_lab.sources import RAW
from replay_lab.timeline import load

from .design import ROOT
from .effects import lines_of
from .field import pointer
from .local import packets
from .packets import clean, tag
from .real import population
from .score import get, lines
from .ticket_prepare import REQUEST, THREAD, material


def index(name):
    return {r["id"]: r for r in lines_of(name)}


def measure(parent, path):
    tok = tokenizer(path)
    cache = {}

    def count(s):
        h = tag(s)
        if h not in cache:
            cache[h] = len(tok.encode(s, add_special_tokens=False).ids)
        return cache[h]

    def history_size(files):
        return sum(count(body) for key, body in files.items() if key.startswith("worklog/"))

    ledger = read_changes(ROOT / "results")
    items = population()
    history = load(RAW)
    packets_by_id, _ = packets(parent / "real")
    field, tickets = index("field"), index("tickets")
    triage, notes = index("triage"), index("thread-notes")
    with (ROOT / "paper/triage-writers.csv").open() as f:
        authors = {r["id"]: r for r in csv.DictReader(f)}
    result = []
    for name in sorted({v["meta"]["repo"] for v in items.values()}):
        events = get(RAW / "events" / (name.replace("/", "__") + ".json"))
        group = [t for t in history if t["repo"] == name]
        for k, item in sorted(items.items()):
            t = item["meta"]
            if t["repo"] != name:
                continue
            screen = item["job"]
            old, before = archive(group, events, t)
            raw, after = archive(group, events, at_assignment(t))
            assert all(a["end"] <= t["start"] and a["available"] < t["created"] for a in after)
            assert fingerprint(old) == screen["document_hash"]
            assert history_size(old) == int(screen["tokens"])
            assert len(before) == int(screen["worklog"])
            digest = fingerprint(raw)
            # The earlier availability audit covers the 952 screened assignments only.
            assert (k in field) == (screen["in_queue"] == screen["reviewable"] == "1")
            if k in field:
                assert (old != raw) == (k in ledger)
            if k in ledger:
                assert ledger[k]["documents"] == digest
            assert old.keys() <= raw.keys()
            changed = [path for path in old if old[path] != raw[path]]
            assert all(path.startswith("worklog/") for path in changed)
            record = dict(
                id=k,
                assignment=digest,
                updated=len(changed),
                earlier=len(after),
                tokens=history_size(raw),
                cutoff=t["base_time"],
                opened=t["created"],
            )
            if k in field:
                job = field[k]
                assert job["fingerprint"] == digest and len(after) == job["worklog"]
                descriptions = []
                for r in job["notes"]:
                    if "pointer" in r:
                        note, _ = pointer(items[r["id"]], events)
                        assert tag(note) == r["pointer"]
                        descriptions.append(note)
                assert len(descriptions) == job["count"]
                record["field"] = dict(
                    request=count(clean(raw["request.txt"])),
                    comments=count(clean(raw.get("discussion.txt", ""))),
                    notes=sum(map(count, descriptions)),
                    count=len(descriptions),
                )
            if k in tickets:
                job = tickets[k]
                subset, files = material(item, group, triage[k], notes[k], packets_by_id[k])
                assert subset.items() <= job.items()
                assert len(after) == job["worklog"]
                assert (
                    fingerprint({a: b for a, b in raw.items() if a.startswith("worklog/")})
                    == job["raw_earlier"]
                )
                memo = get(parent / "real/triage" / (k + ".author.json"))["note"]
                assert tag(memo) == job["note"] and count(memo) == int(authors[k]["memo_tokens"])
                request, comments = files.pop(REQUEST), files.pop(THREAD)
                assert job["masked_discussion"] or count(comments) == triage[k]["tokens"]
                record["ticket"] = dict(
                    earlier=job["earlier"],
                    request=count(request),
                    comments=count(comments),
                    notes=count(memo),
                    tokens=history_size(files),
                )
            result.append(record)
        print(name, len(result), len(cache), flush=True)
    assert len(result) == 167
    lines(ROOT / "paper/reader-sizes.jsonl", sorted(result, key=lambda r: r["id"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--parent", type=Path, required=True)
    p.add_argument("--tokenizer", type=Path, required=True)
    args = p.parse_args()
    measure(args.parent, args.tokenizer)
