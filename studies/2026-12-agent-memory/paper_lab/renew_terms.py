"""Read complete changed lines only. No replay of any project code."""

import argparse
from pathlib import Path

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from review.renew_terms import P, read, sha, terms_for
from review.upkeep_calendar import validate

from .projected import MAX_BLOB
from .projected_review import blobid
from .score import lines
from .watch_points import line_text


def texts(repo, name, targets):
    for j in range(0, len(targets), 32):
        block = targets[j : j + 32]
        keys = [f"{rev}:{name}" for rev, ok in block if ok]
        data = (
            git(repo, "cat-file", "--batch", data="".join(k + "\n" for k in keys).encode())
            if keys
            else b""
        )
        pos = 0
        for rev, mode in block:
            if mode:
                assert mode in (1, 2)
                sep = data.index(b"\n", pos)
                oid, kind, n = data[pos:sep].split()
                assert kind == b"blob" and 0 <= int(n) <= MAX_BLOB
                pos = sep + 1 + int(n)
                raw = data[sep + 1 : pos]
                assert (
                    blobid(raw) == oid.decode()
                    and data[pos : pos + 1] == b"\n"
                    and b"\0" not in raw
                )
                pos += 1
                yield line_text(raw)
            else:
                yield []
        assert pos == len(data)


def altered(before, after, hunks):
    old = new = 0
    for start, n, dest, m in hunks:
        j = start - int(bool(n))
        k = dest - int(bool(m))
        assert before[old:j] == after[new:k]
        old, new = j + n, k + m
        yield from before[j:old]
        yield from after[k:new]
    assert before[old:] == after[new:]


def collect(root):
    repos = {n: r for n, r, _ in repositories(RAW)}
    needed = {int(v["n"]) for v in read(P / "upkeep-review.csv") if int(v["drift"])}
    ledger = []
    for t, reason, terms, d in validate():
        q = terms_for(reason, terms)
        targets = [(t["landing"], int(bool(t["line"])))] + [
            (v["rev"], v["new"]) for v in d["events"]
        ]
        docs = texts(repos[t["project"]], t["path"], targets)
        before = next(docs)
        if t["line"]:
            assert t["digest"] == sha(before[t["line"] - 1])
        copies = [before] if t["n"] in needed else None
        events = []
        for v, after in zip(d["events"], docs, strict=True):
            change = list(altered(before, after, v["edits"]))
            assert len(change) == v["changed"]
            changed = "\n".join(change).lower()
            events.append(
                dict(
                    rev=v["rev"],
                    pos=v["pos"],
                    text=sha("\n".join(after)),
                    lines=len(after),
                    matched=[[j for j, w in enumerate(keys) if w in changed] for keys in q],
                )
            )
            if copies is not None:
                copies.append(after)
            before = after
        if copies is not None:
            lines(root / "questions/channels/renew" / f"{t['n']}.jsonl", copies)
        ledger.append(dict(n=t["n"], words=q, events=events))
    lines(P / "renew-terms.jsonl", ledger)
    print("Histories", len(ledger), "file copies", len(needed))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    collect(p.parse_args().root)
