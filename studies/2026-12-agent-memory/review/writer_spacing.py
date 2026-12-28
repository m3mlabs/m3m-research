"""Identify changes inside the saved reason after the writer ratings were sealed.

Read the private replies once to recover whitespace runs without adding content
to the shared edition. For disclosed reasons the reader can authenticate every
reconstructed answer, including its prefix, with the original response hash.
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

if __package__:
    from .portfolios import P, emit, encode, read
    from .prediction import digest, fields
else:
    from portfolios import P, emit, encode, read
    from prediction import digest, fields

INPUT = P / "writer-spaces.jsonl"
OUTPUT = P / "writer-spaces.json"


def sources():
    for series, filename in [
        ("forecast", "forecast-writers.csv"),
        ("syntax", "syntax-responses.jsonl"),
        ("author", "author-replies.jsonl"),
    ]:
        texts = fields(read(P / (series + "-text.jsonl")))
        for row in read(P / filename):
            if row.get("status") == "save" or row.get("accepted"):
                note = texts.pop(row["id"])
                assert note["hash"] == row["message"]
                yield series, row, note
        assert not texts


def parse_answer(answer, site, alternate):
    # SAVE and the site code can be separated by whitespace or punctuation.
    # Only changes inside the explanation count here.
    middle = r",?\s+Site\s+" if alternate else r"\s+"
    prefix = rf"(\s*SAVE{middle}{site}[.:,]?\s+)"
    m = re.fullmatch(prefix + r"(\S(?:.*\S)?)(\s*)", answer, re.S | re.I)
    assert m and not m[3]
    return m[1], m[2]


def proof(series, row, folder):
    k = row["id"]
    path = (
        folder / "integration-author" / ("%04d.json" % row["seq"])
        if series == "author"
        else folder / "predict" / "output" / (k + ".json")
    )
    answer = json.loads(path.read_text(encoding="utf-8"))["visible"]
    assert digest(answer) == row["response"]
    prefix, reason = parse_answer(answer, int(row["choice"]) + 1, series == "syntax")
    assert digest(" ".join(reason.split())) == row["message"]
    edits = [[i, m[0]] for i, m in enumerate(re.finditer(r"\s+", reason)) if m[0] != " "]
    return dict(id=k, series=series, prefix=prefix, edits=edits, original=digest(reason))


def check(series, row, note, rec):
    assert rec["id"] == row["id"] and rec["series"] == series
    assert set(rec) == {"id", "series", "prefix", "edits", "original"}
    pos = int(row["choice"]) + 1
    assert parse_answer(rec["prefix"] + "end", pos, series == "syntax") == (rec["prefix"], "end")
    changed = dict(rec["edits"])
    assert bool(changed) == (rec["original"] != row["message"])
    assert len(changed) == len(rec["edits"])
    assert all(type(i) is int and s.isspace() and s != " " for i, s in changed.items())
    if note["omitted"]:
        assert not note["text"]
        return
    body = note["text"]
    assert digest(body) == row["message"] and " ".join(body.split()) == body
    words = body.split()
    assert all(0 <= i < len(words) - 1 for i in changed)
    original = words[0] + "".join(changed.get(i, " ") + s for i, s in enumerate(words[1:]))
    assert digest(original) == rec["original"]
    assert digest(rec["prefix"] + original) == row["response"]


def rejected(folder, write):
    """Check whether changing the count rule alone would admit format failures."""
    path = P / "writer-lengths.jsonl"
    rows = [r for r in read(P / "author-replies.jsonl") if r["status"] == "format"]
    if folder:
        evidence = []
        for row in rows:
            src = folder / "integration-author" / ("%04d.json" % row["seq"])
            text = json.loads(src.read_text(encoding="utf-8"))["visible"]
            assert digest(text) == row["response"]
            m = re.fullmatch(r"SAVE\s+([1-9])[.:,]?\s+(.+)", " ".join(text.split()), re.I)
            assert m and m[2].isprintable()
            evidence.append(
                json.dumps(
                    dict(
                        id=row["id"],
                        response=row["response"],
                        site=int(m[1]),
                        words=len(m[2].split()),
                        chars=len(m[2]),
                    ),
                    sort_keys=True,
                )
            )
        emit(path, "".join(x + "\n" for x in evidence), write)
    evidence = read(path)
    assert len(evidence) == len(rows)
    for v, r in zip(evidence, rows):
        assert (v["id"], v["response"]) == (r["id"], r["response"])
        assert r["prefix"] == "save" and 1 <= v["site"] <= r["count"]
        assert 12 <= v["chars"] <= 760 and v["words"] > 65
    print("Outside word limit", Counter(x["words"] for x in evidence))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, help="Root for the original sessions")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    items = list(sources())
    if args.private:
        proof_text = "".join(
            json.dumps(proof(s, r, args.private), sort_keys=True) + "\n" for s, r, _ in items
        )
        emit(INPUT, proof_text, args.write)
    evidence = read(INPUT)
    assert len(evidence) == len(items)
    n, withheld, affected = Counter(), Counter(), Counter()
    ids = []
    for (s, r, t), rec in zip(items, evidence):
        check(s, r, t, rec)
        n[s] += 1
        if t["omitted"]:
            withheld[s] += 1
        if rec["edits"]:
            affected[s] += 1
            assert not t["omitted"] and s == "author" and len(rec["edits"]) == 1
            assert rec["edits"][0][1] == "  "
            ids.append(rec["id"])
    sample = [
        x for x in read(P / "author-basis.csv") if x["number"] == x["first"] and int(x["sample"])
    ]
    support = [r for r in sample if r["grade"] == "supported"]
    candidates = [r for r in sample if r["earlier"] in ids]
    matches = [r for r in read(P / "author-match.csv") if r["earlier"] in ids]
    unaffected = sum(r["earlier"] not in ids for r in support)
    stats = dict(
        all=n,
        withheld=withheld,
        changed=affected,
        releases=ids,
        sample=len(sample),
        supported=len(support),
        low=unaffected,
        high=unaffected + len(candidates),
        affected_sample=[int(r["number"]) for r in candidates],
        affected_pairs=[int(r["number"]) for r in matches],
    )
    print(stats)
    emit(OUTPUT, encode(stats), args.write)
    rejected(args.private, args.write)


if __name__ == "__main__":
    main()
