"""Prepare and inspect public records without route results or judgments."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from review.path_review import DESIGN, P, frame, labels, publish

from .coding import combine
from .content import load_one, prepare
from .exposure import clean
from .score import lines


def create(folder):
    jobs = [
        dict(number=i, id=key, earlier=old, source="trace")
        for i, (key, old) in enumerate(frame()[-1], 1)
    ]
    prepare(folder, jobs, DESIGN)


def check(folder, start, final):
    rows = [json.loads(v) for v in (P / DESIGN).read_text().splitlines()]
    assigned = labels()
    assert 1 <= start <= len(assigned) + 1
    if final:
        assert start == 1 and len(assigned) == len(rows)
    _, refs = combine(assigned[start - 1 :], rows[start - 1 : len(assigned)], folder, DESIGN)
    print(
        "Total",
        len(assigned),
        "newly checked",
        len(assigned) - start + 1,
        "with",
        len(refs),
        "source lines",
    )
    if final:
        lines(P / "path-review-evidence.jsonl", refs)
        publish(True)


def words(line):
    return set(re.findall("[a-zA-Z_][a-zA-Z_0-9]{3,}", line.lower())) - {
        "that",
        "assert",
        "asserts",
        "true",
        "false",
        "test",
        "empty",
        "this",
        "return",
        "self",
        "null",
        "else",
        "should",
        "function",
        "public",
        "private",
        "static",
        "import",
        "none",
        "with",
        "from",
        "what",
        "issue",
        "class",
        "name",
        "const",
        "string",
        "type",
        "when",
        "errors",
        "data",
        "value",
        "examples",
        "feature",
        "request",
        "code",
        "like",
        "then",
        "error",
        "expected",
        "have",
        "there",
        "using",
        "first",
        "will",
        "given",
        "mode",
        "must",
        "default",
        "case",
        "only",
        "used",
        "would",
        "expect",
        "line",
        "call",
        "other",
        "more",
        "following",
        "some",
        "warn",
        "text",
    }


def changes(rows):
    selected = []
    for i, line in enumerate(rows, 1):
        if (
            not line.startswith(("+", "-"))
            or line.startswith(("+++", "---"))
            or not re.search("[a-zA-Z]{2}", line)
        ):
            continue
        selected.append((i, line, words(line)))
    return selected


def sample(dossier, size):
    doc = dossier["documents"]
    print("#", dossier["number"], dossier["earlier"], "->", dossier["id"].rsplit("-", 1)[-1])
    edits = {k: changes(doc[k]) for k in ("G", "L")}
    topics = {}
    for k, key in [("G", "E"), ("L", "R")]:
        desc = clean(doc[key][0].replace("[issue] ", ""))
        topics[k] = words(desc)
        print(key + "1", desc[:114])
    for k in ("G", "L"):
        other = "G" if k == "L" else "L"
        common = Counter(wd for _, _, w in edits[other] for wd in w)

        def rate(row):
            _, s, w = row
            return (
                len(w & topics[k]) * 1.4
                + len(w & topics[other]) * 1.6
                + sum(1 + min(common[z], 3) * 0.1 for z in w if z in common)
                + 0.5 * s.startswith("+")
                - 0.8 * ("http" in s)
            )

        ranked = sorted(edits[k], key=rate, reverse=True)
        top = []
        used = set()
        for a in ranked:
            if not a[2] - used:
                continue
            top.append(a)
            used.update(a[2])
            if len(top) >= size:
                break
        if not top:
            top = edits[k][:size]
        for i, s, _ in sorted(top):
            print(k + str(i), clean(s)[:107])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "show", "progress", "combine"])
    parser.add_argument("ids", type=int, nargs="*")
    parser.add_argument("--folder", type=Path, default=P.parent.parent / "path-docs")
    parser.add_argument("--size", type=int, default=3)
    parser.add_argument("--start", type=int, default=1)
    args = parser.parse_args()
    if args.action == "prepare":
        create(args.folder)
    elif args.action == "show":
        for num in args.ids:
            sample(load_one(args.folder, num, DESIGN), args.size)
    else:
        check(args.folder, args.start, args.action == "combine")
