"""Review the union of structural candidates and actual local returns."""

import argparse
import csv
import json
import re
from pathlib import Path

from review.exposure import frame, paths, previous, summarize

from .coding import combine
from .content import load_one, prepare
from .design import ROOT
from .score import lines, stable, table

INDEX = "exposure.jsonl"
P = ROOT / "paper"


def make(folder):
    jobs = [
        dict(number=j, id=r["id"], earlier=r["prior"], source="portfolio")
        for j, r in enumerate(frame(), 1)
    ]
    prepare(folder, jobs, INDEX)


def entries():
    out = []
    for path in sorted((P / "exposure").glob("*.tsv")):
        with path.open() as f:
            out.extend(csv.reader(f, delimiter="\t"))
    assert len(out) <= 217
    return out


def verify(folder, partial=False):
    labels = entries()
    cases = [json.loads(s) for s in (P / INDEX).read_text().splitlines()]
    if partial:
        cases = cases[: len(labels)]
    else:
        assert len(labels) == 217
        old = previous()
        for c in cases[217:]:
            d = old[c["id"], c["earlier"]]
            labels.append(
                [
                    str(c["number"]),
                    d["assessment"],
                    d["support"],
                    d["evidence"],
                    d["interpretation"],
                ]
            )
    coded, proofs = combine(labels, cases, folder, INDEX)
    print("Checked", len(coded), "records,", len(proofs), "source anchors.")
    if partial:
        return
    rows = [
        dict(**r, **paths(x), previous=int(bool(x["code"])))
        for r, x in zip(coded, frame(), strict=True)
    ]
    assert len(rows) == 232
    lines(P / "exposure-evidence.jsonl", proofs)
    table(P / "exposure-review.csv", rows)
    stable(
        P / "exposure-results.json", json.dumps(summarize(rows), sort_keys=True, indent=2) + "\n"
    )


def clean(line):
    text = re.sub(r"\S+@\S+\.\w+", "[address]", " ".join(line.split()))
    return re.sub(r"https?://\S+", "", text)


def show(row):
    doc = row["documents"]
    print("#", row["number"], row["earlier"], "->", row["id"].rsplit("-", 1)[-1])
    for key in ("E", "G", "R", "L"):
        text = doc[key]
        if key in ("E", "R"):
            if text:
                print(key + "1", clean(text[0].replace("[issue] ", ""))[:120])
            if len(text) > 1:
                print(key + "2", clean(text[1])[:115])
            continue
        changes = [
            (i, clean(v))
            for i, v in enumerate(text, 1)
            if v.startswith(("+", "-"))
            and not v.startswith(("+++", "---"))
            and re.search("[a-zA-Z]{2}", v)
        ]
        if not changes:
            continue
        adds = [pair for pair in changes if pair[1][0] == "+"] or changes
        for j in sorted({0, len(adds) // 2, len(adds) - 1}):
            i, v = adds[j]
            print(key + str(i), v[:111])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["prepare", "show", "progress", "combine"])
    p.add_argument("ids", nargs="*", type=int)
    p.add_argument("--folder", type=Path, default=ROOT.parent / "exposure-docs")
    args = p.parse_args()
    if args.action == "prepare":
        make(args.folder)
    elif args.action == "show":
        for n in args.ids:
            show(load_one(args.folder, n, INDEX))
    else:
        verify(args.folder, args.action == "progress")
