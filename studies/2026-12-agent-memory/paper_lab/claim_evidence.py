"""Make separate blinded views for the parent code and five earlier Git messages."""

import argparse
import json
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.citation_history import PAPER, build, read, sha
from review.citation_search import rankings
from review.cited_claims import interpretable

from .backrefs import visible
from .score import lines

LIMIT = 16_000


def snippet(repo, parent, file):
    if not file["runs"]:
        return [], {}
    body = git(repo, "show", parent + ":" + file["path"])
    assert digest(body) == file["blob"]
    raw = body.split(b"\n")
    if raw and not raw[-1]:
        raw.pop()
    assert len(raw) == file["length"]
    content = [
        (n, raw[n - 1].decode(errors="replace").rstrip("\r"))
        for a, b, _ in file["runs"]
        for n in range(a, b + 1)
    ]
    return content, dict(path=file["path"], sha=file["blob"])


def message(repo, rev, known, index):
    raw = git(
        repo,
        "-c",
        "log.showSignature=false",
        "log",
        "-1",
        "--no-notes",
        "--no-decorate",
        "--format=format:%B",
        rev,
    )
    body = raw.decode(errors="replace").replace("\r", "")
    if rev in known:
        assert sha(body) == known[rev]
    return list(enumerate(visible(body).split("\n"), 1)), dict(rev=rev, sha=sha(body), pos=index)


def cut(material):
    remaining = LIMIT
    kept, clips = [], []
    for entries, info in material:
        if not entries:
            continue
        seq = len(clips) + 1
        used, char_count, counts = [], 0, []
        for number, value in entries:
            chars = len(value) + 1
            counts.append([number, chars])
            if remaining:
                part = (value + "\n")[:remaining]
                remaining -= len(part)
                char_count += len(part)
                used.append(part)
                kept.append([seq, number, part.rstrip("\n")])
        clips.append(dict(**info, sizes=counts, seen=char_count, excerpt=sha("".join(used))))
    return kept, clips


def create(root):
    mirrors = {name: repo for name, repo, _ in repositories(RAW)}
    selected = interpretable()[1]
    by_review = {r["later"]: i for i, r in enumerate(selected, 1)}
    known = {}
    for line in (PAPER / "citation-inputs.jsonl").read_text().splitlines():
        p = json.loads(line)
        known[p["earlier"]] = p["old_body"]
        known[p["later"]] = p["new_body"]
    queries = {
        item["head"]: item
        for d in read("search")
        for item in d["queries"]
        if item["head"] in by_review
    }
    assert len(queries) == len(selected)
    frame = {d["project"]: [e[0] for e in d["events"]] for d in read("frame")}
    packets = {}
    for cal, _, i, routes, _ in rankings(build()[1]):
        name = cal["project"]
        revs = frame[name]
        target = revs[i]
        if target not in by_review:
            continue
        repo = mirrors[name]
        job = by_review.pop(target)
        record = queries[target]
        assert record["parent"] == revs[i - 1] and record["pos"] == i
        older = sorted(
            routes["fusion"][:5], key=lambda j: sha("|".join(("substitute", name, target, revs[j])))
        )
        body, code = cut(snippet(repo, record["parent"], f) for f in record["files"])
        notes, messages = cut(message(repo, revs[k], known, k) for k in older)
        packets[job] = dict(
            number=job, review=target, code=code, git=messages, first=body, second=notes
        )
    assert not by_review
    values = [packets[k] for k in sorted(packets)]
    lines(root / "backrefs/substitution.jsonl", values)
    lines(
        PAPER / "cited-views.jsonl",
        ({k: v for k, v in r.items() if k not in {"first", "second"}} for r in values),
    )
    for k in ("first", "second"):
        print(
            k,
            sum(len(x[k]) for x in values),
            "lines",
            sum(len(s) for x in values for i, n, s in x[k]),
            "characters",
        )


def view(root, phase, start, count):
    order = interpretable()[1]
    for line, task in zip(
        (root / "backrefs/substitution.jsonl").read_text().splitlines(), order, strict=True
    ):
        data = json.loads(line)
        n = data["number"]
        assert task["later"] == data["review"]
        if not start <= n < start + count:
            continue
        key, clips = ("first", "code") if phase == "code" else ("second", "git")
        print(f"\n{n} |", task["origin_note"])
        for seq, num, text in data[key]:
            if text.strip():
                print(f"{seq}.{num}", text.strip())
        if not data[key]:
            print("(empty)")
        if any(c["seen"] < sum(m for _, m in c["sizes"]) for c in data[clips]):
            print("… clipped")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=("create", "code", "git"))
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--count", type=int, default=3)
    p.add_argument("--root", type=Path, required=True)
    args = p.parse_args()
    if args.phase == "create":
        create(args.root)
    else:
        view(args.root, args.phase, args.start, args.count)
