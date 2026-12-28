"""Construct the four historical comparison collections without reading the target change."""

import csv
import io
import re

from field_lab.history import git
from replay_lab.session import fingerprint
from replay_lab.sources import RAW

from .choices import CHECKS
from .effects import DEST, data, lines_of
from .packets import clean, tag
from .score import get
from .ticket_prepare import REQUEST, THREAD, mask


def checkout(repo, base):
    names = []
    for entry in git(repo, "ls-tree", "-r", "-z", "-l", base).split(b"\0"):
        if not entry:
            continue
        info, path = entry.split(b"\t", 1)
        mode, typ, oid, size = info.split()
        if mode in (b"100644", b"100755") and typ == b"blob" and int(size) <= 2_000_000:
            names.append((oid, int(size), path.decode(errors="replace")))
    stream = io.BytesIO(
        git(repo, "cat-file", "--batch", data=b"".join(h + b"\n" for h, n, p in names))
    )
    for h, n, path in names:
        assert stream.readline().split() == [h, b"blob", str(n).encode()]
        raw = stream.read(n)
        assert len(raw) == n and stream.read(1) == b"\n"
        if b"\0" not in raw:
            yield path, raw.decode(errors="replace")
    assert not stream.read()


def messages(repo, base):
    body = git(repo, "log", "-z", "--format=%H%x00%B", base)
    parts = body.split(b"\0")
    assert parts.pop() == b"" and len(parts) % 2 == 0
    for h, m in zip(parts[::2], parts[1::2], strict=True):
        assert re.fullmatch(b"[0-9a-f]{40}", h)
        yield h.decode(), m.decode(errors="replace")


def additions(repo, base):
    # Walk the entire first-parent chain. Avoid path-limited history simplification.
    body = git(
        repo,
        "log",
        "--format=%x00%H",
        "--first-parent",
        "--full-history",
        "--root",
        "--diff-merges=first-parent",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--src-prefix=a/",
        "--dst-prefix=b/",
        "-U0",
        base,
    )
    expected = git(repo, "rev-list", "--first-parent", base).splitlines()
    groups = body.split(b"\0")
    assert not groups[0] and len(groups) == 1 + len(expected)
    for h, frame in zip(expected, groups[1:], strict=True):
        assert frame.startswith(h + b"\n")
        parts = frame.split(b"\ndiff --git ")
        assert parts[0].strip() == h
        for f in parts[1:]:
            info, sep, blocks = f.partition(b"\n@@ ")
            if not sep:
                continue
            header = next(x for x in info.split(b"\n") if x.startswith(b"+++ "))[4:].rstrip(b"\t")
            if header == b"/dev/null":
                continue
            if header.startswith(b'"b/'):
                assert header.endswith(b'"')
                path = header[3:-1]
            else:
                assert header.startswith(b"b/")
                path = header[2:]
            if not path.lower().endswith((b".py", b".rst", b".txt", b".md")):
                continue
            lines = [s[1:] for s in blocks.split(b"\n") if s.startswith(b"+")]
            if lines:
                key = h.decode() + ":" + path.decode(errors="replace")
                yield key, b"\n".join(lines).decode(errors="replace")


def prepare(parent, case, card, source, comment):
    k = case["id"]
    num = int(card["number"])
    repo = parent / "tickets-ready" / k / "repo"
    base = case["base"]
    assert git(repo, "rev-parse", "HEAD^1").strip().decode() == base
    assert git(repo, "rev-parse", "HEAD").strip().decode() == case["head"]
    request = (repo / REQUEST).read_bytes().decode()
    thread = (repo / THREAD).read_bytes().decode()
    assert tag(request) == case["issue"] and tag(thread) == case["discussion"]
    older = {
        p.relative_to(repo).as_posix(): p.read_bytes().decode()
        for p in sorted((repo / "worklog").glob("*.txt"))
        if p.relative_to(repo).as_posix() not in {REQUEST, THREAD}
    }
    assert len(older) == case["worklog"] and fingerprint(older) == case["earlier"]
    assert all(re.fullmatch("worklog/[0-9a-f]{40}.txt", p) for p in older)
    queries = {"request": request.split("\n", 2)[2], "informed": card["point"] + "\n" + CHECKS[num]}
    witness = None
    if comment:
        event_id = source["urls"][comment - 1]
        archive = get(RAW / "events" / (case["project"].replace("/", "__") + ".json"))
        (event,) = [e for e in archive[k] if e["kind"] == "issue_comment" and e["url"] == event_id]
        assert event["at"] < case["opened"] and tag(event["body"]) == event["sha"]
        witness = mask(clean(event["body"]))
        assert witness and witness in thread
    collections = dict(
        checkout=checkout(repo, base),
        discussions=iter(older.items()),
        messages=messages(repo, base),
        additions=additions(repo, base),
    )
    return queries, collections, witness


def tasks():
    cases = {r["id"]: r for r in lines_of("tickets")}
    sources = {r["id"]: r for r in lines_of("triage")}
    with (DEST / "available.tsv").open() as f:
        prior = {int(r["number"]): int(r["comment"]) for r in csv.DictReader(f, delimiter="\t")}
    assert prior.keys() == CHECKS.keys()
    for card in data("thread-effects"):
        n = int(card["number"])
        k = card["id"]
        if n in prior:
            yield n, (cases[k], card, sources[k], prior[n])
