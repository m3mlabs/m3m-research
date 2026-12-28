"""Fixed-window BM25 on four historical collections. No participant input is changed."""

import argparse
import math
import re
from collections import Counter
from pathlib import Path

from log_lab.archive import terms

from .collect import write
from .effects import DEST
from .packets import tag
from .precedent_corpus import prepare, tasks
from .score import get, lines


def pieces(body):
    for offset in range(0, len(body), 900):
        view = body[offset : offset + 1200]
        yield offset, view
        if offset + 1200 >= len(body):
            break


def index(documents, active):
    seen = set()
    tokens = 0
    frequency = Counter()
    chunks = []
    for src, body in documents:
        assert src not in seen
        seen.add(src)
        for start, view in pieces(body):
            bag = terms(view)
            count = bag.total()
            if not count:
                continue
            partial = {k: bag[k] for k in active.intersection(bag.keys())}
            frequency.update(partial.keys())
            chunks.append((src, start, count, partial, view if partial else None))
            tokens += count
    return len(seen), chunks, tokens, frequency


def exposed(src):
    # Keep hashes and the historical path for reproduction. No subject or author.
    if re.search(r"[\x00-\x1f@]|[a-z0-9]{60}", src, re.I):
        return "redacted/" + tag(src)
    return src


def rank(words, stats, witness, *, retain=2):
    n, chunks, total, freq = stats
    size = len(chunks)
    keys = sorted(words, key=tag)
    counts = [freq[k] for k in keys]
    inverse = {k: math.log1p((size - freq[k] + 0.5) / (freq[k] + 0.5)) for k in keys}

    def score(bag, length):
        norm = 0.3 + 0.9 * length * size / (total or 1)
        hits = sorted(words.intersection(bag.keys()))
        return round(math.fsum(inverse[k] * 2.2 * bag[k] / (bag[k] + norm) for k in hits), 10)

    def proof(label, src, start, length, bag, view):
        return dict(
            source=exposed(src),
            offset=start,
            size=length,
            digest=tag(view),
            chars=len(view),
            score=label,
            hits=[[i, bag[k]] for i, k in enumerate(keys) if k in bag],
        )

    best = {}
    for src, start, length, bag, view in chunks:
        if not bag:
            continue
        value = score(bag, length)
        if value <= 0 or (src in best and value < -best[src][0][0]):
            continue
        order = (-value, tag(view), src, start)
        if src not in best or order < best[src][0]:
            best[src] = (order, length, bag, view)
    matches = sorted(best.values(), key=lambda item: item[0])
    positions = []
    texts = {}
    for (minus, h, src, start), length, bag, body in matches[:3]:
        positions.append(proof(-minus, src, start, length, bag, body))
        if len(positions) <= retain:
            assert texts.setdefault(h, body) == body
    control = {}
    if size and witness:
        raw = terms(witness)
        value = score(raw, raw.total())
        item = proof(value, "held-out", 0, raw.total(), raw, witness)
        rank_key = (-value, item["digest"], "held-out", 0)
        position = 1 + sum(top[0] < rank_key for top in matches)
        control = dict(**item, position=position if value else None)
    return dict(
        terms=[tag(k) for k in keys],
        frequency=counts,
        scoring=len(matches),
        positions=positions,
        witness=control,
    ), texts


def page(parent, n, args):
    job, card, source, comment = args
    k = job["id"]
    queries, documents, control = prepare(parent, *args)
    words = {q: set(terms(v)) for q, v in queries.items()}
    active = set.union(*words.values())
    summaries = {}
    private = {}
    for origin, raw in documents.items():
        stats = index(raw, active)
        q = {}
        for key in words:
            result, text = rank(words[key], stats, control if origin == "discussions" else None)
            private.update(text)
            q[key] = result
        summaries[origin] = dict(
            documents=stats[0], windows=len(stats[1]), tokens=stats[2], queries=q
        )
        del stats
    info = dict(
        number=n,
        id=k,
        base=job["base"],
        issue=job["issue"],
        archive=job["earlier"],
        queries={q: tag(v) for q, v in queries.items()},
        comment=comment,
        collections=summaries,
    )
    return dict(record=info, private=private)


def check():
    text = "abc " * 603
    assert [p for p, b in pieces(text)] == [0, 900, 1800]
    stats = index([("a", "needle " * 240), ("b", "needle"), ("c", "miss")], {"needle"})
    assert stats[0] == 3 and len(stats[1]) == 4 and stats[3]["needle"] == 3
    result, bodies = rank({"needle"}, stats, "needle")
    assert set(x["source"] for x in result["positions"]) == {"a", "b"}
    assert result["witness"]["position"] in {1, 2, 3}
    assert len(bodies) == 2
    assert not rank({"c"}, stats, "needle")[0]["positions"]
    assert not rank({"c"}, index([], {"c"}), "needle")[0]["witness"]


def run(parent, repeat):
    folder = parent / "precedents"
    folder.mkdir(exist_ok=True)
    rows = []
    for n, args in tasks():
        path = folder / f"{n}.json"
        if not path.is_file():
            assert not repeat
            write(path, page(parent, n, args))
        payload = get(path)
        if repeat:
            assert payload == page(parent, n, args)
        record = payload["record"]
        assert record["number"] == n and record["id"] == args[0]["id"]
        assert all(tag(v) == h for h, v in payload["private"].items())
        rows.append(record)
        print(n, len(rows), "of 24", len(payload["private"]), "windows", flush=True)
    assert len(rows) == 24
    if not repeat:
        lines(DEST / "precedents.jsonl", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--repeat", action="store_true")
    p.add_argument("--test", action="store_true")
    a = p.parse_args()
    check()
    if not a.test:
        run(a.root.resolve(), a.repeat)
