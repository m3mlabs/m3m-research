"""Bracket a real transition in the SymPy example. Other transitions may also exist."""

import argparse
from functools import lru_cache
from pathlib import Path

from field_lab.history import git

from .effects import DEST, data
from .real import envs, population
from .score import table
from .solver_case import CASE, probe


def main(folder):
    item = population()[CASE]
    venv = envs(folder)[item["environment"]]
    repo = item["mirror"]
    stages = {row["stage"]: row["rev"] for row in data("solver-case")}
    landing = stages["landing"]
    parent = stages["parent"]
    path = [landing] + git(
        repo, "rev-list", "--first-parent", "--reverse", landing + ".." + parent
    ).decode().splitlines()
    assert path[-1] == parent and git(repo, "rev-parse", path[1] + "^1").decode().strip() == landing
    attempts = []

    @lru_cache(maxsize=None)
    def check(i):
        body = probe(venv, item, path[i], True)
        print(i, path[i][:12], body, flush=True)
        assert body["correct"] or body["exception"] == "AttributeError"
        attempts.append(dict(i=i, rev=path[i], **body))
        return body["correct"]

    low, high = 0, len(path) - 1
    assert not check(low) and check(high)
    while high - low > 1:
        mid = (low + high) // 2
        if check(mid):
            high = mid
        else:
            low = mid
    assert git(repo, "rev-parse", path[high] + "^1").decode().strip() == path[low]
    p = []
    for i in (low, high):
        for undo in (False, True):
            body = probe(venv, item, path[i], undo)
            assert probe(venv, item, path[i], undo) == body
            assert body["correct"] == int(not undo or i == high)
            p.append(dict(i=i, rev=path[i], reversed=int(undo), **body))
    print(low, high)
    table(DEST / "solver-bracket.csv", attempts)
    table(DEST / "solver-change.csv", p)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--envs", type=Path, required=True)
    main(parser.parse_args().envs.resolve())
