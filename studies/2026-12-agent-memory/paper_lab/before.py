"""Rank recoverable evidence strictly before a dated request and its reported answer."""

import argparse
import json
import re
from collections import defaultdict
from itertools import groupby
from pathlib import Path

from field_lab.history import git, show
from log_lab.archive import terms
from replay_lab.sources import RAW, repositories
from review.before_frame import PAPER, sha, shortlists, targets

from .citation_patches import SETTINGS, stream_patches
from .collect import write
from .precedent_corpus import checkout
from .precedents import index, rank
from .score import get, lines

CAP = 2_000_000


def timecut(repo, r):
    parent = show(repo, "rev-parse", r["landing"] + "^1")
    raw = git(repo, *SETTINGS, "rev-list", "--first-parent", "--timestamp", parent)
    stamps = []
    for line in raw.decode("ascii").splitlines():
        date, h = line.split()
        stamps.append((h, int(date)))
    assert stamps[0][0] == parent
    cut = r["cut"]
    # Never choose by date alone. Walk the actual mainline ancestors from the parent.
    j = next(i for i, (_, t) in enumerate(stamps) if t < cut)
    base, when = stamps[j]
    return dict(
        parent=parent,
        base=base,
        time=when,
        stepped=j,
        depth=len(stamps) - j,
        disordered=sum(b[1] > a[1] for a, b in zip(stamps, stamps[1:])),
        excluded=sum(d >= cut for _, d in stamps[j:]),
        ancestry=sha("".join(f"{rev}|{at}\n" for rev, at in stamps[j:])),
    ), stamps[j:][::-1]


def changes(raw, short):
    if short:
        raw = raw[: raw.rfind(b"\n") + 1]
    for entry in (b"\n" + raw).split(b"\ndiff --git ")[1:]:
        info, sep, blocks = entry.partition(b"\n@@ ")
        if not sep:
            continue
        (path,) = [s[4:].rstrip(b"\t") for s in info.split(b"\n") if s.startswith(b"+++ ")]
        if path == b"/dev/null":
            continue
        if path.startswith(b'"b/'):
            assert path.endswith(b'"')
            path = path[3:-1]
        else:
            assert path.startswith(b"b/")
            path = path[2:]
        added = [s[1:] for s in blocks.split(b"\n") if s.startswith(b"+")]
        if added:
            yield path.decode("utf-8", "replace"), b"\n".join(added).decode("utf-8", "replace")


def patch_pool(repo, revs):
    result = {}
    for i, (h, n, digest, raw) in enumerate(stream_patches(repo, revs[-1][0], cap=CAP)):
        assert h == revs[i][0] and len(raw) == min(n, CAP)
        result[h] = (n, digest, list(changes(raw, n > CAP)))
    assert list(result) == [h for h, _ in revs]
    return result


def prefix(revs, pool, cut):
    for h, when in revs:
        if when < cut:
            for path, body in pool[h][2]:
                yield h + ":" + path, body


def log(repo, base, cut, audit):
    raw = git(
        repo,
        *SETTINGS,
        "log",
        "--no-notes",
        "--no-decorate",
        "--format=%H%x00%ct%x00%B",
        "-z",
        base,
        "--",
    )
    parts = raw.split(b"\0")
    assert not parts.pop() and len(parts) % 3 == 0
    audit["reachable"] = len(parts) // 3
    audit["late_messages"] = 0
    for rev, t, m in zip(parts[0::3], parts[1::3], parts[2::3], strict=True):
        assert re.fullmatch(b"[0-9a-f]{40}", rev)
        if int(t) >= cut:
            audit["late_messages"] += 1
        else:
            yield rev.decode(), m.decode("utf-8", "replace")


def query(r, bodies):
    text = bodies[r["question"]]
    parts = text.split("\n")
    ix = r["line"] - 1
    start = sum(len(s) + 1 for s in parts[:ix])
    end = start + len(parts[ix])
    assert parts[ix].strip() and text[start:end] == parts[ix]
    pre = bodies[r["issue"]][:800] + "\n" if r["issue"] else ""
    return dict(request=pre + text[max(0, start - 500) : end + 250], informed=r["query"])


def rank_both(documents, queries, witness, private):
    words = {q: set(terms(v)) for q, v in queries.items()}
    stats = index(documents, set.union(*words.values()))
    results = {}
    for k, v in words.items():
        found, text = rank(v, stats, witness, retain=3)
        results[k] = found
        private.update(text)
    return dict(documents=stats[0], windows=len(stats[1]), tokens=stats[2], queries=results)


def handle(repo, r, others, bodies, genealogy, pool):
    meta, revs = genealogy
    cut = r["cut"]
    base = meta["base"]
    included = [h for h, t in revs if t < cut]
    check = dict(
        shortened=sum(pool[h][0] > CAP for h in included),
        patches=sha("".join(f"{h}|{pool[h][0]}|{pool[h][1]}\n" for h in included)),
    )
    groups = dict(
        checkout=checkout(repo, base),
        discussions=((str(k), bodies[k]) for k in others),
        messages=log(repo, base, cut, check),
        additions=prefix(revs, pool, cut),
    )
    queries = query(r, bodies)
    private = {}
    reports = {}
    for key, docs in groups.items():
        control = bodies[r["answer"]] if key == "discussions" else None
        reports[key] = rank_both(docs, queries, control, private)
    record = dict(
        **r, **meta, **check, queries={k: sha(v) for k, v in queries.items()}, collections=reports
    )
    assert sorted(private) == shortlists(record)
    return dict(record=record, private=private)


def run(root, repeat, limit):
    _, events, rows = targets()
    locations = {p: r for p, r, _ in repositories(RAW)}
    folder = root / "questions" / "before"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    bodies = {
        i + 1: json.loads(a)
        for i, a in enumerate((root / "questions/bodies.jsonl").read_text().splitlines())
    }
    assert len(bodies) == len(events) and all(
        sha(bodies[e["event"]]) == e["scrubbed"] for e in events
    )
    out = {}

    def file(i):
        return folder / f"{i:03d}.json"

    for project, group in groupby(rows, lambda pair: pair[0]["project"]):
        repo = locations[project]
        jobs = list(group)
        if limit and limit != project:
            continue
        pending = defaultdict(list)
        for r, others in jobs:
            i = r["number"]
            if repeat or not file(i).exists():
                info, revs = timecut(repo, r)
                pending[info["depth"]].append((r, others, info, revs))
        while pending:
            deepest = max(pending)
            chain = pending[deepest][0][-1]
            pool = patch_pool(repo, chain)
            for depth in sorted(pending):
                different = []
                for r, others, info, revs in pending[depth]:
                    if chain[depth - 1] != revs[-1]:
                        different.append((r, others, info, revs))
                        continue
                    assert chain[:depth] == revs
                    result = handle(repo, r, others, bodies, (info, revs), pool)
                    path = file(r["number"])
                    if not repeat:
                        write(path, result)
                    assert get(path) == result
                    print(r["number"], project, "repeated" if repeat else "ranked", flush=True)
                if different:
                    pending[depth] = different
                else:
                    del pending[depth]
            del pool
        for r, _ in jobs:
            i = r["number"]
            result = get(file(i))
            record = result["record"]
            assert all(record[k] == v for k, v in r.items())
            assert sorted(result["private"]) == shortlists(record)
            assert all(sha(v) == k for k, v in result["private"].items())
            out[i] = record
    if limit:
        assert out
    else:
        assert len(out) == 76
        lines(PAPER / "before-question.jsonl", [out[i] for i in sorted(out)])


def test():
    raw = b"diff --git a/a b/a\n--- a/a\n+++ b/a\n@@ -1 +1 @@\n-prior\n+next\n@@ -2 +2 @@\n+final"
    assert list(changes(raw, True)) == [("a", "next")]
    assert list(changes(raw, False)) == [("a", "next\nfinal")]
    assert list(changes(raw[:7], True)) == []
    pool = {"yes": (0, "", [("p", "then")]), "no": (0, "", [("later", "later")])}
    assert list(prefix([("yes", 1), ("no", 2)], pool, 2)) == [("yes:p", "then")]
    q = query(
        dict(issue=1, question=2, line=2, query="known"),
        {1: "x" * 965, 2: "a" * 501 + "\nfoo\n" + "b" * 400},
    )
    assert q["request"] == "x" * 800 + "\n" + "a" * 499 + "\nfoo\n" + "b" * 249
    private = {}
    simple = rank_both(
        [(str(i), f"needle {i}") for i in range(9)], {"q": "needle"}, "other", private
    )
    assert len(private) == 3 and simple["queries"]["q"]["witness"]["position"] is None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--only")
    ap.add_argument("--repeat", action="store_true")
    ap.add_argument("--test", action="store_true")
    arg = ap.parse_args()
    test()
    if not arg.test:
        run(arg.root.resolve(), arg.repeat, arg.only)
