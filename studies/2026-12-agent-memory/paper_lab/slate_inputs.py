"""Prepare sealed source packets from pinned Git objects, without executing a project."""

import argparse
import re
from collections import defaultdict
from pathlib import Path

from field_lab.history import digest, git
from memory_lab.backend import MAX_PREFILL
from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER
from review.slate_design import VISIBLE, author, signature, source_text
from review.slates import verify
from review.verify import records

from .backrefs import entries, visible
from .citation_patches import DIFF, SETTINGS
from .collect import write
from .packets import clean, tag, tokenizer
from .score import get, lines
from .site_scores import tokens


def render(tok, messages):
    return tok.apply_chat_template(
        messages, tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort="off"
    )


def compact(tok, s, k, tail=0):
    text = clean(s).strip()
    ids = tokens(tok, text)
    if len(ids) <= k:
        return text, False
    first = k - 6 - tail
    result = tok.decode(ids[:first]) + "\n[…]\n" + (tok.decode(ids[-tail:]) if tail else "")
    while len(tokens(tok, result)) > k:
        first -= 1
        assert first > 0
        result = tok.decode(ids[:first]) + "\n[…]\n" + (tok.decode(ids[-tail:]) if tail else "")
    return result, True


def clean_patch(data):
    # Keep original additions, removals and headers. Omit object-number lines.
    text = data.decode("utf-8", errors="replace").replace("\r", "")
    text = re.sub(r"(?m)^index [0-9a-f]+\.\.[0-9a-f]+(?: \d+)?\n", "", text)
    return clean(visible(text))


def material(tok, repo, meta, message, purpose, project):
    rev = meta["head"]
    assert meta["parent"] and re.fullmatch("[a-f0-9]{40}", rev)
    raw = git(repo, *SETTINGS, "diff", *DIFF, meta["parent"], rev, "--")
    assert (len(raw), digest(raw)) == (meta["size"], meta["patch"])
    # Only the current diff is allowed into a query. Restrict expanding an
    # extremely long diff to a generous leading and trailing region.
    if len(raw) > 262144:
        diff = clean_patch(raw[:196608]) + "\n[…]\n" + clean_patch(raw[-65536:])
    else:
        diff = clean_patch(raw)
    pieces = {}
    stats = {}

    def keep(key, text, budget, end=0):
        short, cut = compact(tok, text, budget, end)
        pieces[key] = short
        stats[key] = dict(digest=tag(short), tokens=len(tokens(tok, short)), truncated=cut)

    if "query" in purpose:
        keep("query", diff, 1024, 256)
    if "candidate" in purpose:
        paths = git(
            repo,
            *SETTINGS,
            "diff",
            "--no-renames",
            "--no-ext-diff",
            "--no-textconv",
            "--name-only",
            "-z",
            meta["parent"],
            rev,
            "--",
        ).decode("utf-8", errors="replace")
        title, _, text = visible(message).partition("\n")
        keep("title", title, 48)
        keep("paths", visible(" ".join(paths.split("\0"))), 48)
        keep("message", text, 192)
        keep("patch", diff, 384, 64)
        keep("excerpt", source_text(pieces), VISIBLE)
    receipt = dict(
        project=project, head=rev, patch=meta["patch"], pieces=stats, reduced=len(raw) > 262144
    )
    if "candidate" in purpose:
        task = author(project, pieces)
        body = render(tok, task)
        receipt.update(
            log=tag(message), author=signature(task), input=tag(body), tokens=len(tokens(tok, body))
        )
        assert 0 < receipt["tokens"] <= MAX_PREFILL
    return dict(pieces=pieces, receipt=receipt)


def plan(folder, tok):
    targets = defaultdict(dict)
    usage = defaultdict(set)
    slates = records("slates")
    verify(slates)
    for row in slates:
        if not 0 < row["original"] <= 5:
            continue
        name = row["project"]
        pairs = [("candidate", s) for s in row["candidates"]] + [("query", row["query"])]
        for kind, v in pairs:
            k = v["head"]
            usage[k].add(kind)
            assert targets[name].setdefault(k, v) == v
    folder.mkdir(exist_ok=True, parents=True)
    results = []
    for name, repo, tip in repositories(RAW):
        if name not in targets:
            continue
        by_revision = targets.pop(name)
        for head, _, text in entries(repo, tip):
            if head not in by_revision:
                continue
            v = by_revision.pop(head)
            key = folder / (head + ".json")
            if not key.exists():
                write(key, material(tok, repo, v, text, usage[head], name))
            row = get(key)
            data = row["receipt"]
            assert data["head"] == head and data["patch"] == v["patch"]
            for k, val in row["pieces"].items():
                assert tag(val) == data["pieces"][k]["digest"]
            assert ("query" in data["pieces"]) == ("query" in usage[head])
            assert ("input" in data) == ("candidate" in usage[head])
            results.append(data)
            if len(results) % 200 == 0:
                print("Prepared", len(results), flush=True)
        assert not by_revision
    assert len(results) == len(usage) and not targets
    lines(PAPER / "slate-material.jsonl", sorted(results, key=lambda x: x["head"]))
    print(len(results), "dated objects prepared", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    args = p.parse_args()
    plan(args.root / "shortlist" / "texts", tokenizer(args.model))
