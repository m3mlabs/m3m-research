"""Inspect a first-parent patch at each later message picked by the fixed search."""

import argparse
import json
from collections import Counter
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.citation_frame import sha
from review.other_claims import P, frame
from review.portfolios import read

from .other_witnesses import patch, rank, scrub
from .score import lines


def excerpt(text, terms, filenames, previous):
    # Check the change itself, including removals. Keep context from its file.
    # Fixed-size limits protect against enormous generated lines.
    raw = text.split("\n")
    starts = [i for i, s in enumerate(raw) if s.startswith("diff --git ")]
    # Git lists a type change (e.g. file to symlink) once with --name-only
    # but emits two adjacent patch sections, deletion and creation.
    headers = [raw[i] for i in starts]
    paths = list(dict.fromkeys(headers))
    assert len(paths) == len(filenames)
    section = dict(zip(paths, filenames))
    assert headers == sorted(headers, key={k: i for i, k in enumerate(paths)}.get)
    options = []
    for file, (lo, hi) in enumerate(zip(starts, [*starts[1:], len(raw)])):
        if hi - lo < 4:
            continue
        head = section[headers[file]]
        for i in range(lo + 1, hi):
            s = raw[i]
            if s[:1] not in ("+", "-") or s.startswith(("+++ ", "--- ")):
                continue
            view = raw[max(lo + 1, i - 1) : min(hi, i + 2)]
            line = "\n".join(t for t in view if len(t) <= 4000)
            count, hits = rank(line, terms)
            direct, _ = rank(s[:4000], terms)
            options.append(((count, direct, int(head in previous), min(hits, 6)), -i, lo, hi, file))
    anchors = []
    out = []
    for score, neg, lo, hi, file in sorted(options, reverse=True):
        i = -neg
        if any(abs(v - i) <= 4 for v in anchors):
            continue
        if not score[0] and anchors:
            break
        if anchors and score[0] == 1 and not score[2]:
            continue
        anchors.append(i)
        for j in range(max(lo + 1, i - 1), min(hi, i + 2)):
            s = " ".join(scrub(raw[j]).split())
            if len(s) > 250:
                hit = min((s.lower().find(t) for t in terms if t in s.lower()), default=0)
                start = max(hit - 90, 0)
                s = s[:1] + "…" + s[start : start + 250] + "…" if start else s[:250] + "…"
            if s:
                out.append([j + 1, section[headers[file]], s])
        if len(anchors) == 2:
            break
    return len(raw), sorted(out)


def build(root):
    cards, _, hs = frame()
    directory = root / "questions" / "channels" / "delta"
    directory.mkdir(exist_ok=True)
    repos = {n: m for n, m, _ in repositories(RAW)}
    records = []
    for x, old, sel in zip(
        cards, read(P / "channel-landing.jsonl"), read(P / "channel-later.jsonl"), strict=True
    ):
        assert x["n"] == old["n"] == sel["n"]
        project = x["project"]
        trail = hs[project]["events"]
        lookup = {r[0]: j for j, r in enumerate(trail)}
        prior = set(old["files"])
        terms = [t.lower() for t in x["terms"]]
        examples = []
        report = []
        for d in sel["groups"]["l"]["view"]:
            version = d["target"]
            pos = lookup[version]
            assert pos > x["position"]
            parent = trail[pos - 1][0]
            names, text = patch(repos[project], parent, version)
            size, body = excerpt(text, terms, names, prior)
            intersect = sorted(prior.intersection(names))
            report.append(
                dict(
                    target=version,
                    index=pos,
                    at=trail[pos][1],
                    parent=parent,
                    files=len(names),
                    shared=intersect,
                    paths=sha(json.dumps(names)),
                    lines=size,
                    chars=len(text),
                    seen=[v[0] for v in body],
                    digest=sha(json.dumps(body)),
                )
            )
            examples.append(dict(filenames=names, body=body))
        entry = dict(n=x["n"], changes=report)
        records.append(entry)
        lines(directory / (str(x["n"]) + ".jsonl"), [entry, examples])
        print("Patch", x["n"], len(records), sum(len(k["body"]) for k in examples), flush=True)
    lines(P / "channel-changes.jsonl", records)
    print(Counter(len(k["changes"]) for k in records))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    build(p.parse_args().root)
