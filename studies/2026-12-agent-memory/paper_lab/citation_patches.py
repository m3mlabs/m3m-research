"""Index patches from the pinned bare histories. Keep counts and digests only."""

import argparse
import hashlib
import re
import subprocess
from array import array
from collections import Counter
from pathlib import Path

from field_lab.history import ENV, digest, git
from replay_lab.sources import RAW, repositories
from review.citation_history import PAPER, build, index_projects, sha
from review.citation_patches import CAP, choose

from .collect import write
from .score import get, lines

DIFF = ("--no-renames", "--no-ext-diff", "--no-textconv", "--no-color", "-U0")
SETTINGS = ("-c", "core.hooksPath=/dev/null", "-c", "log.showSignature=false")
MARKER = re.compile(rb"\x00([0-9a-f]{40})\x00")
WORDS = re.compile(rb"[a-z0-9]{3,}")
HEX = re.compile(rb"[a-f0-9]{7,}")


def parse(data):
    in_hunk = False
    selected = []
    for row in data[:CAP].split(b"\n"):
        if row.startswith(b"diff --git "):
            in_hunk = False
            selected.append(row[11:])
        elif row.startswith(b"@@ "):
            in_hunk = True
        elif in_hunk and row[:1] in (b"+", b"-"):
            selected.append(row[1:])
    return Counter(
        w
        for w in WORDS.findall(b" ".join(selected).lower())
        if not w.isdigit() and not HEX.fullmatch(w)
    )


def sections(stream, block=2**19):
    # Use the format separator plus a complete revision. A NUL inside a text hunk
    # alone is insufficient. Retain one extra byte to remove the newline separator.
    carry = b""
    while True:
        piece = stream.read(block)
        if not piece:
            yield False, carry
            break
        data = carry + piece
        start = 0
        for match in MARKER.finditer(data):
            j = match.start()
            if j > start:
                assert data[j - 1] == 10
                yield False, data[start : j - 1]
            yield True, match[1].decode("ascii")
            start = match.end()
        cut = max(start, len(data) - 43)
        yield False, data[start:cut]
        carry = data[cut:]


def changes(stream, block=2**19, *, cap=CAP):
    rev, key, lead, n, start = None, hashlib.sha256(), bytearray(), 0, True
    for marker, value in sections(stream, block):
        if marker:
            if rev:
                yield rev, n, key.hexdigest(), bytes(lead)
            rev, key, lead, n, start = value, hashlib.sha256(), bytearray(), 0, True
        elif value:
            assert rev
            if start:
                assert value[:1] == b"\n"
                value = value[1:]
                start = False
            n += len(value)
            key.update(value)
            lead.extend(value[: cap - len(lead)])
    if rev:
        yield rev, n, key.hexdigest(), bytes(lead)


def stream_patches(repo, tip, *, cap=CAP):
    args = [
        "git",
        "-C",
        repo,
        *SETTINGS,
        "log",
        "--reverse",
        "--first-parent",
        "--root",
        "--diff-merges=first-parent",
        "--no-notes",
        "--no-decorate",
        "--format=format:%x00%H%x00",
        "-p",
        *DIFF,
        tip,
        "--",
    ]
    with subprocess.Popen(args, env=ENV, stdout=subprocess.PIPE) as worker:
        try:
            yield from changes(worker.stdout, cap=cap)
            if worker.wait():
                raise ValueError("git log failed")
        finally:
            if worker.poll() is None:
                worker.kill()


def independent(repo, revs, i):
    data = git(repo, *SETTINGS, "diff", *DIFF, revs[i - 1], revs[i], "--")
    return len(data), digest(data), parse(data)


def project(repo, cal, revs):
    name = cal["project"]
    last = max(cal["reviews"])
    checks = {i: independent(repo, revs, i) for i in cal["reviews"]}
    words = sorted(set().union(*(t[2] for t in checks.values())))
    index = {w: j for j, w in enumerate(words)}
    occ = [array("I") for _ in words]
    include = {}
    manifest, queries = [], []
    for i, (rev, size, key, lead) in enumerate(stream_patches(repo, revs[last])):
        assert rev == revs[i] and i <= last and len(lead) == min(size, CAP)
        counts = parse(lead)
        manifest.append([size, key, sum(counts.values())])
        if i in checks:
            assert checks.pop(i) == (size, key, counts), (name, rev, "diff mismatch")
            tokens = sorted([index[w], n, len(occ[index[w]]) // 2] for w, n in counts.items())
            for _, term, _, _ in choose(i, tokens):
                include[term] = len(occ[term])
            queries.append(dict(pos=i, head=rev, terms=tokens, diff=key))
        if i != last:
            for w, count in counts.items():
                j = index.get(w)
                if j is not None:
                    occ[j].extend((i, count))
        if i and not (i % 5000):
            print(name, i, "of", last + 1, flush=True)
    assert len(manifest) == last + 1 and not checks
    return dict(
        project=name,
        tip=revs[last],
        cap=CAP,
        revisions=sha("".join(revs[: last + 1])),
        manifest=manifest,
        queries=queries,
        hashes=[sha(w.decode("ascii")) for w in words],
        postings=[[term, list(occ[term][:k])] for term, k in sorted(include.items())],
    )


def test():
    import io

    assert parse(
        b"diff --git a/pY/django b/abc\n+++ b/ignore\n@@ -1 +1 @@\n"
        b"-old 123 6ff3a09\n+new word\n context\n"
        b"diff --git a/path b/path\n+++ ignore\n"
    ) == {b"django": 1, b"abc": 1, b"old": 1, b"new": 1, b"word": 1, b"path": 2}
    parts = [b"", b"diff --git one\n+xx\0yy\n", b"", b"Z" * (CAP + 1) + b"\n", b""]
    record = b"\n".join(
        b"\0" + ("%040x" % i).encode() + b"\0" + (b"\n" if part else b"") + part
        for i, part in enumerate(parts)
    )
    for size in (13, 42, 43, 73, 1200, 2**20):
        assert list(changes(io.BytesIO(record), size)) == [
            ("%040x" % i, len(v), digest(v), v[:CAP]) for i, v in enumerate(parts)
        ]


def main(root, only):
    test()
    mirrors = {n: m for n, m, _ in repositories(RAW)}
    directory = root / "backrefs" / "patches"
    directory.mkdir(parents=True, exist_ok=True)
    files = []
    for i, (cal, _, revs) in enumerate(index_projects(build()[1]), 1):
        name = cal["project"]
        if only and name != only:
            continue
        f = directory / (name.replace("/", "__") + ".json")
        if not f.exists():
            write(f, project(mirrors[name], cal, revs))
        result = get(f)
        assert result["project"] == name and result["tip"] == revs[max(cal["reviews"])]
        files.append(f)
        print(i, name, len(result["manifest"]), len(result["queries"]), flush=True)
    if only:
        assert len(files) == 1
    else:
        assert len(files) == 50
        lines(PAPER / "citation-patches.jsonl", (get(f) for f in files))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--only")
    opts = ap.parse_args()
    main(opts.root.resolve(), opts.only)
