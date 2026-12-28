"""Distinguish re-editing old lines from sharing a busy file in a Git sample."""

from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

from .archive import git
from .mine import RESEARCH_CUTOFF, screen
from .run import save

HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", re.M)
BLAME = re.compile(rb"^([a-f0-9]{40}) \d+ (\d+)(?: \d+)?$", re.M)


def changed_lines(diff, padding=3):
    """Line numbers in the parent. An insertion follows the given line."""
    actual, around = set(), set()
    for start, size in HUNK.findall(diff):
        i = int(start)
        count = int(size or b"1")
        actual.update(range(i, i + count))
        first = i if count else i + 1
        around.update(range(max(1, first - padding), i + count + padding + (not count)))
    return actual, around - actual


def lineage(repo, late, path):
    parent = late + "^1"
    delta = git(
        repo, "diff", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", parent, late, "--", path
    )
    edits, nearby = changed_lines(delta)
    if b"new file mode" in delta or not (edits or nearby):
        return {}, {}
    blame = git(repo, "blame", "--first-parent", "--porcelain", parent, "--", path)
    direct, adjacent = defaultdict(list), defaultdict(list)
    for revision, line in BLAME.findall(blame):
        n = int(line)
        if n in edits:
            direct[revision.decode()].append(n)
        elif n in nearby:
            adjacent[revision.decode()].append(n)
    return dict(direct), dict(adjacent)


def enrich(repo, sample):
    cache = {}
    pair_stats = defaultdict(Counter)
    origin_stats = defaultdict(Counter)
    for row in sample["candidates"]:
        early = row["earlier"]["sha"]
        strongest = {}
        for late in row["later_candidates"]:
            rel = late["issue_relation"]
            hits = {}
            for path in late["common"]:
                key = late["sha"], path
                if key not in cache:
                    cache[key] = lineage(repo, *key)
                direct, close = cache[key]
                if early in direct or early in close:
                    hits[path] = dict(direct=direct.get(early, []), near=close.get(early, []))
            level = 2 if any(v["direct"] for v in hits.values()) else int(bool(hits))
            kind = ("file_only", "near", "direct")[level]
            late.update(overlap=kind, lines_in_parent=hits)
            pair_stats[rel][kind] += 1
            strongest[rel] = max(strongest.get(rel, -1), level)
        for rel, level in strongest.items():
            origin_stats[rel][("file_only", "near", "direct")[level]] += 1
    sample["summary"].update(
        overlap_by_pair=dict(pair_stats), strongest_per_earlier_commit=dict(origin_stats)
    )
    return sample


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--cutoff", default=RESEARCH_CUTOFF)
    args = p.parse_args()
    sample = enrich(args.repo, screen(args.repo, cutoff=args.cutoff))
    save(args.out, sample)
    print(sample["summary"])


if __name__ == "__main__":
    main()
