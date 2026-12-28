"""A conservative word-level census across the entire historical sample. Never executes a repository."""

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from field_lab.history import ENV, digest, git
from replay_lab.links import EXT, source_path
from replay_lab.opening import assignments
from replay_lab.sources import RAW, repositories
from replay_lab.timeline import load, visible

from .content import archive
from .effects import bundle
from .ranking import diff, index
from .score import get, stable

TOKEN = re.compile(rb"(?<![a-zA-Z0-9_])[A-Za-z][A-Za-z0-9_]{5,95}(?![a-zA-Z0-9_])")
COMMENTS = (b"#", b"//", b"/*", b"*", b"<!--")


def added(body):
    start = False
    found = set()
    for line in body.split(b"\n"):
        if line.startswith(b"diff --git "):
            start = False
        elif line.startswith(b"@@ "):
            start = True
        elif start and line.startswith(b"+"):
            txt = line[1:].strip()
            if txt and not txt.startswith(COMMENTS):
                found.update(TOKEN.findall(txt))
    return found


def shared(repo, t):
    tests = {p for p in t["test_paths"] if Path(p).suffix.lower() in EXT}
    prod = {p for p in t["paths"] if source_path(p)} - set(t["test_paths"])
    keys = set()
    if prod and tests:
        a = added(diff(repo, t, sorted(prod)))
        b = added(diff(repo, t, sorted(tests)))
        keys = {x.lower() for x in a & b}
    return prod, tests, sorted(keys)


def missing(repo, t, keys, paths):
    """Reduce common words on the changed files, then search every current file and path."""
    if not keys:
        return []
    base = t["base"]
    listed = git(repo, "ls-tree", "-rz", "--name-only", base)
    names = listed.lower()
    left = [k for k in keys if k not in names]
    current = set(listed.split(b"\0"))
    for file in sorted(paths):
        if not left:
            break
        if file.encode() in current:
            blob = git(repo, "show", base + ":" + file).lower()
            left = [k for k in left if k not in blob]
    out = []
    for term in left:
        status = subprocess.run(
            [
                "git",
                "grep",
                "--threads=1",
                "--no-textconv",
                "-a",
                "-F",
                "-i",
                "-q",
                "-e",
                term.decode(),
                base,
                "--",
            ],
            stdin=subprocess.DEVNULL,
            cwd=repo,
            env=dict(ENV, LC_ALL="C"),
            capture_output=True,
            timeout=360,
        )
        if status.returncode == 1:
            out.append(term)
        elif status.returncode:
            raise ValueError((base, status.stderr[:120]))
    return out


def sources(t, group, docs, ranks):
    items = docs[t["id"]]
    earlier = {r["id"]: r for r in visible(group, t)}
    assert sorted(ranks) == sorted(earlier)
    for e in items:
        if e["at"] < t["created"]:
            if e["kind"] in ("issue", "issue_comment"):
                yield ("issue" if e["kind"] == "issue" else "discussion", None, None, e, None)
        elif e["at"] <= t["available"]:
            yield ("subsequent", None, None, e, None)
    for rank, key in enumerate(ranks, 1):
        for e in docs[key]:
            if e["at"] < t["created"] and e["at"] <= t["base_time"]:
                yield (
                    "archive",
                    rank,
                    key,
                    e,
                    max(e["at"], earlier[key]["available"]) < t["issue_created"],
                )


def documents(t, group, docs, ranks, terms):
    result = {key: dict(substrings=set(), hits=[]) for key in terms}
    if terms:
        for source, rank, document, event, old in sources(t, group, docs, ranks):
            assert digest(event["body"].encode()) == event["sha"]
            content = (event.get("title", "") + "\n" + event["body"]).encode().lower()
            candidates = [w for w in terms if w in content]
            if not candidates:
                continue
            tokens = set(TOKEN.findall(content))
            for w in candidates:
                result[w]["substrings"].add(source)
                if w in tokens:
                    result[w]["hits"].append(
                        dict(
                            source=source,
                            rank=rank,
                            document=document,
                            early=old,
                            url=event["url"],
                            kind=event["kind"],
                            at=event["at"],
                            sha=digest(content),
                        )
                    )
    return {
        w.decode(): dict(substrings=sorted(v["substrings"]), hits=v["hits"])
        for w, v in result.items()
    }


def rows():
    stored = load(RAW)
    by = bundle(stored, lambda r: r["repo"])
    ranks = index(RAW / "opening-rankings.jsonl")
    mirrors = {name: path for name, path, _ in repositories(RAW)}
    cases = sorted(assignments(RAW, stored), key=lambda t: (t["repo"], t["start"], t["id"]))
    assert len(cases) == len(ranks) == 2168
    for t in cases:
        name = t["repo"]
        yield t, mirrors[name], by[name], ranks[t["id"]]["bm25"]


def location(tmp, key):
    assert re.fullmatch(r"[\w.-]+", key)
    return tmp / (key + ".json")


def scan(tmp):
    tmp.mkdir(parents=True, exist_ok=True)
    totals = Counter()
    for i, (t, repo, group, ranks) in enumerate(rows(), 1):
        dst = location(tmp, t["id"])
        if dst.exists():
            d = get(dst)
            assert d["id"] == t["id"] and d["base"] == t["base"]
        else:
            prod, tests, matched = shared(repo, t)
            absent = missing(repo, t, matched, prod | tests)
            evidence = documents(t, group, archive(t["repo"]), ranks, absent)
            d = dict(
                id=t["id"],
                project=t["repo"],
                language=t["language"],
                base=t["base"],
                opened=t["created"],
                start=t["start"],
                issue=t["issue"],
                pr=t["pr"],
                partial=t["partial"],
                production=len(prod),
                tests=len(tests),
                archive=len(ranks),
                terms=[k.decode() for k in matched],
                evidence=evidence,
            )
            stable(dst, json.dumps(d, sort_keys=True) + "\n")
        totals.update(
            dict(
                with_files=int(bool(d["production"] and d["tests"])),
                shared=int(bool(d["terms"])),
                names=len(d["terms"]),
                missing=len(d["evidence"]),
            )
        )
        if i % 50 == 0 or i == 2168:
            print(i, d["project"], dict(totals), flush=True)


def check():
    patch = b"+++ b/ignore_me\n@@ -11 +11 @@\n+// ignored\n+    print('Some__KW', 44, foo, _other)\n-deletedWord\n+nameAB Abcdef 44notvalid\n"
    assert added(patch) == {b"Some__KW", b"nameAB", b"Abcdef"}
    assert TOKEN.findall(b" hello_ abcdef " + b"a" * 97 + b".") == [b"hello_", b"abcdef"]
    assert b"abcdef" not in TOKEN.findall(b"xabcdef")
    earlier = dict(repo="x", id="y", landing="z", canonical="x", end=0, available=1)
    t = dict(
        id="job",
        repo="x",
        pr="http://test",
        landing="o",
        canonical="x",
        start=2,
        issue="test",
        created=5,
        issue_created=2,
        base_time=4,
        available=10,
    )

    def event(at, kind, body):
        return dict(at=at, kind=kind, body=body, url="local", sha=digest(body.encode()))

    texts = {
        "job": [
            event(1, "issue", "Caseword2"),
            event(4, "issue_comment", "otherid"),
            event(5, "pull", "NewThing"),
        ],
        "y": [event(1, "pr", "caseWORD"), event(5, "review", "NewThing")],
    }
    results = documents(t, [earlier], texts, ["y"], [b"caseword", b"otherid", b"newthing"])
    q = results["caseword"]
    assert q["substrings"] == ["archive", "issue"] and len(q["hits"]) == 1 and q["hits"][0]["early"]
    assert results["otherid"]["substrings"] == ["discussion"]
    assert results["newthing"]["substrings"] == ["subsequent"]
    print("Extractors and cutoffs checked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--check", action="store_true")
    a = parser.parse_args()
    if a.check:
        check()
    else:
        scan(a.out)
