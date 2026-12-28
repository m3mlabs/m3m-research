"""Observe matched responses to a historical move. No participant, agent or project code."""

import argparse
import time
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from field_lab.history import digest, git, show
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety
from review.citation_frame import PAPER, histories
from review.move_sample import BINARY, validate

from .collect import sha, write
from .move_trial import trial
from .moves import records
from .score import get, lines


@lru_cache(maxsize=2400)
def tree(repo, rev):
    try:
        return safety(repo, rev)
    except UnicodeDecodeError:
        return "encoding"


def record_git(repo, positions, r):
    src, dst = r["source"], r["destination"]
    spot = r["site"]
    assert show(repo, "rev-parse", r["move"] + "^1") == r["base"]
    assert show(repo, "rev-parse", r["later"] + "^1") == r["parent"]
    for version, path, oid, k in [
        ("base", src, "old", "start"),
        ("move", dst, "current", "at"),
        ("parent", dst, "current", "at"),
    ]:
        rev = r[version]
        assert show(repo, "rev-parse", rev + ":" + path) == r[oid]
        buf = git(repo, "show", rev + ":" + path)
        raw = records(buf)[spot[k] - 1]
        assert digest(raw) == spot["digest"] and records(buf).count(raw) == 1
    if r["fate"] == "edit":
        buf = git(repo, "show", r["later"] + ":" + dst)
        assert show(repo, "rev-parse", r["later"] + ":" + dst) == r["latest"]
        assert records(buf).count(raw) == spot["later"]
    else:
        assert not show(repo, "--literal-pathspecs", "ls-tree", r["later"], "--", dst)
    head = show(
        repo,
        "--literal-pathspecs",
        "log",
        "-1",
        "--first-parent",
        "--format=%H",
        r["parent"],
        "--",
        dst,
    )
    line = str(spot["at"])
    blame = show(
        repo,
        "--literal-pathspecs",
        "blame",
        "--first-parent",
        "--porcelain",
        "-L",
        line + ",+1",
        r["parent"],
        "--",
        dst,
    ).splitlines()[0]
    oid, old, new, count = blame.split()
    assert int(new) == spot["at"] and count == "1"
    status = [tree(repo, r[k]) for k in ("base", "move", "parent", "later")]
    return dict(
        uid=r["uid"],
        git=head,
        history=positions[head],
        blame=oid,
        origin=positions[oid],
        line=int(old),
        trees=status,
    )


def process(root, phase, item_limit=0):
    folder = root / "moves" / phase
    folder.mkdir(exist_ok=True, parents=True)
    cases = defaultdict(list)
    for r in validate():
        cases[r["project"]].append(r)
    indexes = {h["project"]: h["events"] for h in histories()}
    repos = {n: p.resolve() for n, p, _ in repositories(RAW)}
    if phase == "review":
        cli = root / "release12/target/release/m3m"
        assert sha(cli) == BINARY
    order = list(cases)
    output = []
    t = time.monotonic()
    for idx, name in enumerate(order, 1):
        repo = repos[name]
        positions = {e[0]: n for n, e in enumerate(indexes[name])}
        for r in cases[name]:
            path = folder / (r["uid"] + ".json")
            if not path.exists():
                if phase == "input":
                    result = record_git(repo, positions, r)
                else:
                    source = get(folder.parent / "input" / path.name)
                    print(len(output) + 1, name, r["uid"], flush=True)
                    result = trial(repo, r, source, cli)
                write(path, result)
            data = get(path)
            assert data["uid"] == r["uid"]
            output.append(data)
            if len(output) % 20 == 0:
                print(
                    phase,
                    len(output),
                    "of 727",
                    idx,
                    name,
                    round(time.monotonic() - t, 1),
                    flush=True,
                )
            if item_limit and len(output) >= item_limit:
                return
    assert len(output) == 727
    lines(PAPER / ("moves-" + phase + ".jsonl"), output)
    print(phase, "complete", len(output))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["input", "review"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--limit", type=int, default=0)
    a = p.parse_args()
    process(a.root.resolve(), a.phase, a.limit)
