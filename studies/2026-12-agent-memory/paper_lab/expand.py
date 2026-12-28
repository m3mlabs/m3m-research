"""Replay text-only searches against the question-time tree, with exact passage receipts."""

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from log_lab.archive import terms
from replay_lab.sources import RAW, repositories
from review.before_frame import PAPER, sha, targets

from .before import query
from .collect import write
from .precedent_corpus import checkout
from .precedents import pieces
from .score import get, lines

IDS = re.compile(r"[A-Za-z0-9_]+")
CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")
CODE = re.compile(r"\x60([^\x60]+)\x60")


def identifiers(text):
    for word in IDS.findall(text):
        if "_" in word.strip("_") or CAMEL.search(word):
            yield word


def features(text, plain=None):
    ans = (terms(text) if plain is None else plain).copy()
    for original in identifiers(text):
        if "_" in original:
            ans[original.lower()] += 1
        for atom in original.split("_"):
            camel = CAMEL.split(atom)
            if len(camel) > 1:
                ans.update(t.lower() for t in camel)
    return ans


def weights(text):
    extra = {word.lower() for word in identifiers(text)}
    for code in CODE.findall(text):
        extra.update(features(code))
    return {k: 2 if k in extra else 1 for k in features(text)}


def offsets(text, group):
    raw = text.encode()
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    if starts[-1] < len(text):
        starts.append(len(text))
    items = []
    for r in group:
        first, last = starts[r["first"] - 1], starts[r["last"]]
        assert sha(text) == r["sha"] and sha(text[first:last]) == r["selected"]
        assert raw and len(starts) == r["lines"] + 1
        items.append(
            dict(key=r["key"], first=first, end=last, source=sha(r["path"]), size=len(text))
        )
    return items


class Ranking:
    def __init__(self, fields):
        self.fields = fields
        self.words = set().union(*fields.values())
        self.freq = Counter()
        self.chunks = []
        self.length = self.count = 0

    def accept(self, src, start, view, textlen, counts):
        length = counts.total()
        if length:
            self.count += 1
            self.length += length
            bag = {k: counts[k] for k in self.words.intersection(counts)}
            if bag:
                self.freq.update(bag.keys())
                self.chunks.append((src, start, textlen, view, length, bag))

    def rank(self, name, control, citations):
        fields = self.fields[name]
        total = self.count
        idf = {k: math.log1p((total - self.freq[k] + 0.5) / (self.freq[k] + 0.5)) for k in fields}

        def score(length, bag):
            norm = 0.3 + 0.9 * length * total / (self.length or 1)
            return round(
                math.fsum(
                    idf[k] * 2.2 * bag[k] / (bag[k] + norm) * fields[k]
                    for k in sorted(fields.keys() & bag.keys())
                ),
                10,
            )

        best = {}
        for source, start, size, view, length, bag in self.chunks:
            value = score(length, bag)
            if not value or (source in best and value < -best[source][0][0]):
                continue
            key = (-value, sha(view), source, start)
            if source not in best or key < best[source][0]:
                best[source] = (key, len(view), size)
        matches = sorted(best.values())
        found = []
        for i, ((minus, dg, source, start), chars, size) in enumerate(matches, 1):
            if i <= 30 or source in citations:
                found.append(
                    dict(
                        rank=i,
                        score=-minus,
                        digest=dg,
                        source=sha(source),
                        start=start,
                        chars=chars,
                        size=size,
                    )
                )
        counts = features if name == "code" else terms

        def position(chunks):
            candidates = []
            for start, view in chunks:
                bag = counts(view)
                value = score(bag.total(), bag)
                if value:
                    candidates.append((-value, sha(view), "held-out", start))
            if not candidates:
                return dict(rank=0, score=0)
            key = min(candidates)
            place = 1 + sum(r[0] < key for r in matches)
            return dict(rank=place, score=-key[0], digest=key[1], start=key[3])

        out = dict(results=found, positive=len(matches), windows=self.count, tokens=self.length)
        if total and control:
            out["whole"] = position([(0, control)])
            out["excerpt"] = position(pieces(control))
        return out


def rankings(documents, questions, key, target, control, expected):
    normal = Ranking({name: dict.fromkeys(terms(q), 1) for name, q in questions.items()})
    augmented = Ranking({"code": weights(questions["request"])})
    spans = []
    seen = set()
    for source, body in documents:
        assert source not in seen
        seen.add(source)
        if source in target:
            spans.extend(offsets(body, target[source]))
        path = features(source) if key == "checkout" else {}
        for start, view in pieces(body):
            plain = terms(view)
            normal.accept(source, start, view, len(body), plain)
            extended = features(view, plain)
            extended.update(path)
            augmented.accept(source, start, view, len(body), extended)
    assert not (set(target) - seen)
    assert len(seen) == expected["documents"]
    assert normal.count == expected["windows"] and normal.length == expected["tokens"]
    results = {}
    for engine in (normal, augmented):
        for name in engine.fields:
            r = engine.rank(name, control, target)
            if name != "code":
                prev = expected["queries"][name]
                assert r["positive"] == prev["scoring"]
                for a, b in zip(r["results"][:3], prev["positions"], strict=True):
                    assert a["digest"] == b["digest"] and a["start"] == b["offset"]
                    assert a["score"] == b["score"] and a["chars"] == b["chars"]
                if prev["witness"]:
                    assert r["whole"]["rank"] == (prev["witness"]["position"] or 0)
                    assert r["whole"]["score"] == prev["witness"]["score"]
            results[name] = r
    return results, spans


def run(root, repeat):
    _, events, schedule = targets()
    repositories_by_name = {p: t for p, t, _ in repositories(RAW)}
    cases = {
        r["number"]: r
        for r in map(json.loads, (PAPER / "before-question.jsonl").read_text().splitlines())
    }
    by_number = defaultdict(lambda: defaultdict(list))
    for row in map(json.loads, (PAPER / "directed-files.jsonl").read_text().splitlines()):
        i = row["number"]
        if row["kind"] == "file" and row["commit"] == cases[i]["base"]:
            by_number[i][row["path"]].append(row)
    bodies = {
        i + 1: json.loads(a)
        for i, a in enumerate((root / "questions/bodies.jsonl").read_text().splitlines())
    }
    assert len(bodies) == len(events) and all(
        sha(bodies[e["event"]]) == e["scrubbed"] for e in events
    )
    folder = root / "questions" / "expand"
    folder.mkdir(exist_ok=True, mode=0o700)
    out = []
    for task, archive in schedule:
        i = task["number"]
        file = folder / f"{i:03d}.json"
        r = cases[i]
        assert all(r[k] == v for k, v in task.items())
        if repeat or not file.exists():
            q = query(r, bodies)
            assert {k: sha(v) for k, v in q.items()} == r["queries"]
            tree = checkout(repositories_by_name[r["project"]], r["base"])
            ranked, spans = rankings(
                tree, q, "checkout", by_number[i], None, r["collections"]["checkout"]
            )
            docs = ((str(n), bodies[n]) for n in archive)
            discussion, none = rankings(
                docs, q, "discussions", {}, bodies[r["answer"]], r["collections"]["discussions"]
            )
            assert not none
            record = dict(
                number=i, base=r["base"], citations=spans, checkout=ranked, discussions=discussion
            )
            if not repeat:
                write(file, record)
            assert get(file) == record
            print(i, r["project"], len(spans), flush=True)
        out.append(get(file))
    assert len(out) == 76
    lines(PAPER / "expand.jsonl", out)


def test():
    text = "hello LongName foo_bar " + chr(96) + "code" + chr(96)
    assert weights(text) == {
        "hello": 1,
        "longname": 2,
        "long": 1,
        "name": 1,
        "foo": 1,
        "bar": 1,
        "foo_bar": 2,
        "code": 2,
    }
    assert features("helloThing helloThing") == {"hello": 2, "thing": 2, "hellothing": 2}
    z = "\u00e5\r\nxy\nz"
    r = dict(path="a", key="a:2", first=2, last=2, sha=sha(z), selected=sha("xy\n"), lines=3)
    assert offsets(z, [r])[0]["first"] == 3
    m = Ranking(dict(request={"a": 1}))
    for j in range(4):
        m.accept(str(j), 0, "a z", 3, terms("a z"))
    ans = m.rank("request", "a", {})
    assert ans["positive"] == 4 and ans["whole"]["rank"] == 1
    assert ans["excerpt"] == ans["whole"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--repeat", action="store_true")
    ap.add_argument("--test", action="store_true")
    args = ap.parse_args()
    test()
    if not args.test:
        run(args.root, args.repeat)
