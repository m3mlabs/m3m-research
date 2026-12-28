"""Present the exact writer evidence in a route-masked order. No retrieval ledger loaded."""

import argparse
import re
from pathlib import Path

from review.prediction import assess_writers, check_reviews, digest, plan, presentation

from .prospective import P, instructions, read
from .score import lines


def blocks(r, root):
    body = read(root, r)
    _, prefix = body.split("\n\nOriginal issue\n")
    episode, more = prefix.split("\n\nDiscussion through integration\n")
    discussion, more = more.split("\n\nRegression test change\n")
    tests, menu = more.split("\n\nLocations in the merged production change")
    parts = {"I": episode, "D": discussion, "T": tests}
    display = re.split(r"\n\nSite [1-8]  ", menu)
    assert not display[0] and len(display) == len(r["spans"]) + 1
    for i, j in enumerate(r["menu"], 1):
        assert display[i].startswith(r["spans"][j] + "\n")
        parts["S" + str(i)] = display[i]
    return parts


def passages(parts):
    records = {}
    for k, txt in parts.items():
        if k.startswith("S"):
            records[k] = txt
        chosen = [q.rstrip() for q in txt.splitlines() if q.strip()]
        for i, line in enumerate(chosen, 1):
            records[k + ("." if k.startswith("S") else "") + str(i)] = line
    return records


def cases(root, mode):
    authors, _, d, s = plan()
    writers = assess_writers(authors)
    saved = {k for k, r in writers.items() if r["status"] == "save"}
    early, late = presentation(d, s, saved)
    if mode == "match":
        check_reviews("basis")

    def one(i):
        assert 1 <= i <= (len(early) if mode == "basis" else len(late))
        k = early[i - 1][0] if mode == "basis" else late[i - 1][1]
        r = authors[k]
        place, body = instructions(root, r)
        assert digest(body) == writers[k]["message"] and place == int(writers[k]["location"])
        parts = blocks(r, root)
        out = dict(n=i, note=body, evidence=passages(parts), parts=parts)
        if mode == "basis":
            site = f"S{int(writers[k]['choice']) + 1}"
            out["site"] = site
        else:
            pair = d[late[i - 1]]
            out.update(fact=pair["interpretation"], relation=pair["assessment"])
        return out

    return len(early) if mode == "basis" else len(late), one


def pretty(record, format="short", width=0):
    def clip(line):
        return line if not width or len(line) <= width else line[:width] + " […]"

    n = record["n"]
    print("\n", n, record["note"])
    if "fact" in record:
        print("Later", record["relation"], record["fact"])
    if format == "only":
        return
    site = record.get("site")
    if format == "short" and site:
        print("Selected", site, clip(record["parts"][site]))
        print("I3", clip(record["evidence"].get("I3", "")))
    elif format == "short":
        return
    else:
        if site:
            print("Selected", site)
        for k, txt in record["evidence"].items():
            if format != "all" and not re.fullmatch(format, k):
                continue
            if format == "all" and re.fullmatch(r"S[1-8]", k):
                continue
            print(k, clip(txt))


def refs(root, mode, partial):
    n, one = cases(root, mode)
    labels = check_reviews(mode, partial=partial)
    entries = []
    for r in labels:
        i = r["number"]
        evidence = one(i)["evidence"]
        for key in r["refs"].split():
            assert key in evidence, (i, key)
            entries.append(dict(number=i, ref=key, sha256=digest(evidence[key])))
    print("Validated", len(labels), "of", n, "and", len(entries), "excerpt references")
    if not partial:
        lines(P / ("forecast-" + mode + ".jsonl"), entries)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["test", "basis", "match"])
    p.add_argument("mode", choices=["show", "progress", "finish"], nargs="?", default="show")
    p.add_argument("--root", type=Path, default=Path("../predict"))
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int)
    p.add_argument("--fields", default="short")
    p.add_argument("--width", type=int, default=0)
    a = p.parse_args()
    if a.stage == "test":
        authors = plan()[0]
        for r in authors.values():
            parts = blocks(r, a.root)
            assert all("S" + str(i + 1) in passages(parts) for i in range(len(r["menu"])))
        print(len(authors), "complete input documents checked")
    elif a.mode == "show":
        maximum, reader = cases(a.root, a.stage)
        print("Total", maximum)
        for idx in range(a.start, min(a.end or a.start, maximum) + 1):
            pretty(reader(idx), a.fields, a.width)
    else:
        refs(a.root, a.stage, a.mode != "finish")
