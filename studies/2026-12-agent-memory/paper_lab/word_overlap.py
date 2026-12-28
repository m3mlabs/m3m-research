"""Count exact query words in what readers saw without exporting the underlying text."""

import argparse
from collections import Counter
from pathlib import Path

from memory_lab.backend import verify
from review.citation_frame import PAPER, sha
from review.slate_design import ARMS, common, option
from review.slate_orders import WEIGHTS, schedules
from review.verify import records, rows

from .at_review import author_path
from .citation_patches import HEX, WORDS
from .collect import sha as digest
from .packets import tokenizer
from .score import get, lines
from .slate_trial import author_file, load_case, shorten


def terms(text):
    data = text.encode("utf-8").lower()
    return {w for w in WORDS.findall(data) if not w.isdigit() and not HEX.fullmatch(w)}


def profile(query, options):
    assert len(options) == 5
    words = terms(query)
    menu = [terms(x) for x in options]
    freq = Counter(w for x in menu for w in x)
    counts = []
    for text, group in zip(options, menu):
        hist = Counter(freq[w] for w in words & group)
        counts.append(
            dict(digest=sha(text), words=len(group), overlaps=[hist[d] for d in range(1, 6)])
        )
    return dict(query=sha(query), words=len(words), options=counts)


def test():
    assert terms("23 xyz_123 xyz_12345 abcdef0 Ångström EFGg4") == {b"xyz", b"ngstr", b"efgg4"}
    p = profile("aAB aab abc xyz aab", ["aab abc", "xyz aab", "abc", "abc", "abc"])
    assert p["words"] == 3
    assert p["options"][0]["overlaps"] == [0, 1, 0, 1, 0]
    assert p["options"][1]["overlaps"] == [1, 1, 0, 0, 0]


def run(root, model, late):
    assert verify(model) == WEIGHTS
    tok = tokenizer(model)
    early = root / "shortlist"
    folder = root / "at-review"
    queue, ix, _ = schedules()
    if late:
        authors = {(r["id"], r["head"]): r for r in records("late-writes")}
        tasks = {r["id"] for r in rows("late-choices") if r["late"] not in ("0", "")}
        prefix = "late"
    else:
        authors = {r["head"]: r for r in records("slate-writes")}
        tasks = {r["id"] for r in rows("slate-choices") if r["git"] != "0"}
        prefix = "slate"
    out = []
    cache = {}
    for job in queue:
        k = job["id"]
        if k not in tasks:
            continue
        query, cards = load_case(early, ix, job)
        notes = {}
        for j, head in enumerate(job["order"], 1):
            key = (k, head) if late else head
            if key not in cache:
                path = (
                    author_path(folder, dict(seq=job["seq"], slot=j))
                    if late
                    else author_file(early, head)
                )
                assert digest(path) == authors[key]["receipt"]
                value = shorten(tok, get(path)["raw"])[0]
                assert sha(value) == authors[key]["note"]
                cache[key] = value
            notes[head] = cache[key]
        for arm in ("late",) if late else ("header", *ARMS):
            contents = []
            for head in job["order"]:
                kind = "note" if late else arm
                card = cards[head]
                body = common(card) if kind == "header" else option(card, kind, notes[head])
                expected = (
                    authors[k, head]["shown"] if late else authors[head]["forms"][kind]["digest"]
                )
                assert sha(body) == expected
                contents.append(body)
            out.append(dict(id=k, arm=arm, **profile(query, contents)))
    assert len(out) == len(tasks) * (1 if late else 5)
    lines(PAPER / (prefix + "-words.jsonl"), out)
    print(len(out), "word profiles checked against displayed text")


if __name__ == "__main__":
    test()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--late", action="store_true")
    a = p.parse_args()
    run(a.root, a.model, a.late)
