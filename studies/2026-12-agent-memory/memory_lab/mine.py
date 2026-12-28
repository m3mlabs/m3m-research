"""Sample earlier commits with a full look-ahead window and retain all non-repeats."""

from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

from .archive import git
from .run import save

RESEARCH_CUTOFF = "f169a922155f3966192aac1fd06ef83c2b52f457"


def entry(repo, sha):
    subject = git(repo, "show", "-s", "--format=%s", sha).decode()
    issue = re.search(r"^\w+\(#(\d+)\)", subject)
    paths = (
        git(repo, "diff", "--no-renames", "--name-only", sha + "^1", sha, "--", "src/", "crates/")
        .decode()
        .splitlines()
    )
    return dict(
        sha=sha, issue=issue[1] if issue else None, paths=sorted(p for p in paths if p.endswith(".rs"))
    )


def pairs(history, horizon):
    if horizon <= 0 or len(history) <= horizon:
        raise ValueError("Need a positive horizon shorter than the observed history")
    for i, early in enumerate(history[:-horizon]):
        leads = []
        for lag, late in enumerate(history[i + 1 : i + horizon + 1], 1):
            common = sorted(set(early["paths"]) & set(late["paths"]))
            if not common:
                continue
            a, b = early["issue"], late["issue"]
            relation = "unknown" if not a or not b else "same" if a == b else "different"
            leads.append(dict(sha=late["sha"], lag=lag, common=common, issue_relation=relation))
        yield dict(earlier=early, later_candidates=leads)


def screen(repo, cutoff=RESEARCH_CUTOFF, count=100, horizon=20):
    if not re.fullmatch("[0-9a-f]{40}", cutoff) or count < 1 or horizon < 1:
        raise ValueError("Use a pinned revision and positive sizes")
    n = count + horizon
    hashes = git(repo, "rev-list", "--first-parent", "-n", str(n + 1), cutoff).decode().splitlines()
    if len(hashes) <= n:
        raise ValueError("Choose a shorter history so each commit has a parent")
    history = [entry(repo, sha) for sha in reversed(hashes[:n])]
    rows = list(pairs(history, horizon))
    code = [r for r in rows if r["earlier"]["paths"]]
    repeats = [r for r in code if r["later_candidates"]]
    summary = dict(
        revision=cutoff,
        first=history[0]["sha"],
        earlier_commits=len(rows),
        horizon=horizon,
        touches_rust=len(code),
        any_repeat=len(repeats),
        no_repeat=len(code) - len(repeats),
        with_different_issue=sum(
            any(p["issue_relation"] == "different" for p in r["later_candidates"]) for r in repeats
        ),
        candidate_pairs=dict(
            Counter(p["issue_relation"] for r in repeats for p in r["later_candidates"])
        ),
    )
    return dict(summary=summary, candidates=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--count", type=int, default=100)
    p.add_argument("--horizon", type=int, default=20)
    p.add_argument("--cutoff", default=RESEARCH_CUTOFF)
    args = p.parse_args()
    dataset = screen(args.repo, args.cutoff, args.count, args.horizon)
    save(args.out, dataset)
    print(dataset["summary"])


if __name__ == "__main__":
    main()
