"""Enumerate all following first-parent events before matching decisions to tasks."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from field_lab.calendar import START, TIPS, WINDOW
from field_lab.history import git
from native_lab.bundle import require

from .setup import sample


def history(source, project):
    rev = TIPS[project][0]
    rows = git(
        source / (project + ".git"),
        "log",
        "--first-parent",
        "--reverse",
        "--diff-merges=first-parent",
        "--name-only",
        "--no-renames",
        "--no-ext-diff",
        "--format=%x1e%H%x09%ct%x09%s",
        f"--since-as-filter=@{START}",
        rev,
    )
    for part in rows.decode(errors="replace").split("\x1e")[1:]:
        head, *lines = part.splitlines()
        sha, ts, title = head.split("\t", 2)
        yield dict(sha=sha, stamp=int(ts), title=title, paths=[v for v in lines if v])


def iso(t):
    return datetime.fromtimestamp(t, UTC).date().isoformat()


def follow(rows, origins):
    starts = {sha: i for i, sha in origins.items()}
    past = {}
    for index, r in enumerate(rows):
        sha, stamp = r["sha"], r["stamp"]
        active = {i: s for i, s in past.items() if 0 <= stamp - s[0] <= WINDOW}
        if active:
            yield dict(
                commit=sha,
                date=iso(stamp),
                title=r["title"],
                paths=r["paths"],
                prior=sorted(active),
                shared=sorted(i for i, (_, _, paths) in active.items() if paths.intersection(r["paths"])),
                position=index,
            )
        if sha in starts:
            past[starts[sha]] = (stamp, index, set(r["paths"]))
    require(set(origins) == set(past), "Unseen first-parent event")
    require(
        all(rows[-1]["stamp"] >= stamp + WINDOW for stamp, _, _ in past.values()), "Truncated follow-up"
    )


def inventory(source):
    group = {}
    for i, s in sample().items():
        group.setdefault(s["project"], {})[i] = s["commit"]
    return {
        project: list(follow(list(history(source, project)), origins))
        for project, origins in group.items()
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--seal", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    require(len(json.loads(a.seal.read_text())["assignments"]) == 3 * len(sample()), "Incomplete freeze")
    data = inventory(a.source)
    a.out.write_text(json.dumps(data, indent=2) + "\n")
    for project, rows in data.items():
        print(project, len(rows), "unique later changes", sum(len(e["prior"]) for e in rows), "pairs")


if __name__ == "__main__":
    main()
