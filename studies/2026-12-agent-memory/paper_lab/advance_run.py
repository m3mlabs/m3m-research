"""Use the frozen offer stream in fresh stores with the same Git and patch comparisons."""

import argparse
from collections import defaultdict
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.advance import PAPER, read
from review.advance_frame import frame, plan, projects
from review.citation_history import read as earlier
from review.citation_store import screen, stored
from review.move_sample import BINARY

from . import citation_patches, citation_review, citation_search
from .citation_history import history
from .collect import sha, write
from .score import get, lines


def messages():
    result = defaultdict(dict)
    for evidence in (earlier("inputs"), read("inputs")):
        for r in evidence:
            d = result[r["project"]]
            for k, field in (("earlier", "old_body"), ("later", "new_body")):
                assert d.setdefault(r[k], r[field]) == r[field]
    return result


def stages(root, phase, cli):
    data = frame()
    folder = root / "advance" / phase
    folder.mkdir(parents=True, exist_ok=True)
    repos = {n: m.resolve() for n, m, _ in repositories(RAW)}
    output = []
    if phase == "review":
        assert cli and sha(cli) == BINARY
        print("Verified optimized CLI", BINARY)
        inventory = iter(read("screen"))
    if phase == "search":
        checks = messages()
    if phase == "patch":
        citation_patches.test()
    if phase == "history":
        jobs = ((j[0], j, None, None) for j in plan(data))
    else:
        jobs = ((c["project"], c, s, r) for c, s, r in projects(data))
    for i, (name, cal, sites, revs) in enumerate(jobs, 1):
        sub = folder / name.replace("/", "__")
        sub.mkdir(exist_ok=True)
        f = sub / "data.json"
        repo = repos[name]
        if phase == "review":
            scanned = next(inventory)
            screen(cal, sites, revs, scanned)
        if not f.exists():
            if phase == "history":
                value = history(repo, cal)
            elif phase == "screen":
                value = citation_review.inspect(sub, repo, cal, sites, revs)
            elif phase == "review":
                value = citation_review.evaluate(sub, repo, cal, scanned, cli)
            elif phase == "search":
                value = citation_search.project(repo, cal, sites, revs, sub, checks[name])
            elif phase == "patch":
                value = citation_patches.project(repo, cal, revs)
            write(f, value)
        record = get(f)
        assert record["project"] == name
        if phase == "screen":
            screen(cal, sites, revs, record)
        elif phase == "review":
            stored(cal, sites, revs, scanned, record)
        output.append(f)
        print(phase, i, name, "completed", flush=True)
    assert len(output) == 67
    if phase == "review":
        assert not list(inventory)
    lines(PAPER / ("advance-" + phase + ".jsonl"), (get(f) for f in output))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["history", "screen", "review", "search", "patch"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cli", type=Path)
    a = p.parse_args()
    stages(a.root.resolve(), a.phase, a.cli.resolve() if a.cli else None)
