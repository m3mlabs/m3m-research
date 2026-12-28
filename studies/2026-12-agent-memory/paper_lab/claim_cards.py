"""Limit the reading view to one side, preserving the source's redacted line numbers."""

import argparse
import json
from pathlib import Path

from review.cited_claims import claims, frame, interpretable


def load(root):
    source = root / "backrefs/cards.jsonl"
    messages = {}
    for line in source.read_text().splitlines():
        row = json.loads(line)
        for k, label, field in [("earlier", "old_body", "before"), ("later", "new_body", "after")]:
            target = row[k]
            claim = (row[label], row[field])
            assert claim == messages.setdefault(target, claim)
    return messages


def validate(record, pair, label, phase):
    assert record[0] == pair[label]
    line = pair[phase + "_line"]
    body = record[1].split("\n")
    assert line <= len(body) and body[line - 1].strip(), (phase, pair[phase], line)


def view(root, section):
    texts = load(root)
    if section == "origin":
        rows = frame()[0]
    elif section == "fate":
        observed, rows = claims()
        for r in observed:
            validate(texts[r["earlier"]], r, "old_body", "origin")
    else:
        observed, _ = claims()
        assessed, relevant = interpretable()
        for r, t in zip(observed, assessed, strict=True):
            assert r["later"] == t["later"]
            validate(texts[r["earlier"]], r, "old_body", "origin")
            if t["fate"]:
                validate(texts[r["later"]], dict(r, **t), "new_body", "fate")
        print("Checked", len(assessed), "pairs,", len(relevant), "for ordinary sources")
        return
    for n, r in enumerate(rows, 1):
        key, label = ("earlier", "old_body") if section == "origin" else ("later", "new_body")
        digest, message = texts[r[key]]
        assert digest == r[label]
        yield n, message, r.get("origin_note", "")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("section", choices=["origin", "fate", "check"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--start", default=1, type=int)
    p.add_argument("--count", default=10, type=int)
    p.add_argument("--width", default=1800, type=int)
    a = p.parse_args()
    for n, message, point in view(a.root, a.section):
        if n < a.start or n >= a.start + a.count:
            continue
        print(f"\n{n} |", point, end="\n" if point else " ")
        for i, part in enumerate(message[: a.width].split("\n"), 1):
            if part.strip():
                print(f"{i} {part.strip()}")
        if len(message) > a.width:
            print("…", len(message))
