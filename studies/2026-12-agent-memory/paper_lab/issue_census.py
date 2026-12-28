"""Retrieve deeper Git histories. Reuse the earlier route-free review presentation."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.issue_census import FOLDER, LIST, P, frame, labels, read

from .coding import combine
from .collect import write
from .content import load_one, prepare
from .path_history import full_log
from .path_review import sample
from .score import get, lines


def histories(folder):
    folder.mkdir(parents=True, exist_ok=True)
    repos = {name: path for name, path, _ in repositories(RAW)}
    queue = [(repos[p["project"]], x) for p in read(P / "issue-routes.jsonl") for x in p["readers"]]

    def one(pair):
        repo, job = pair
        k = job["id"]
        rev = job["rev"]
        path = folder / (k + ".json")
        if not path.exists():
            files = [full_log(repo, rev, w["cell"]["path"], w["log"]) for w in job["windows"]]
            write(path, dict(id=k, rev=rev, logs=files))
        row = get(path)
        assert (row["id"], row["rev"]) == (k, rev)
        assert len(row["logs"]) == len(job["windows"]) == 3
        assert all(log[:5] == w["log"] for log, w in zip(row["logs"], job["windows"]))
        return row

    results = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        for row in pool.map(one, queue):
            results.append(row)
            if len(results) % 100 == 0:
                print(len(results), flush=True)
    assert len(results) == 952
    lines(P / "issue-logs.jsonl", results)


def assemble(folder):
    jobs = [
        dict(number=i, id=k, earlier=old, source="trace")
        for i, (k, old) in enumerate(frame()[-1], 1)
    ]
    prepare(folder, jobs, LIST)


def verify(folder, start, final):
    items = read(P / LIST)
    grades = labels(FOLDER)
    assert 1 <= start <= len(grades) + 1 <= len(items) + 1
    if final:
        assert start == 1 and len(grades) == len(items)
    _, cites = combine(grades[start - 1 :], items[start - 1 : len(grades)], folder, LIST)
    print(
        len(grades),
        "of",
        len(items),
        "checked",
        len(grades) - start + 1,
        "cases with",
        len(cites),
        "anchors",
    )
    if final:
        lines(P / "issue-screen-evidence.jsonl", cites)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["logs", "prepare", "show", "verify", "finish"])
    p.add_argument("ids", type=int, nargs="*")
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--size", type=int, default=2)
    p.add_argument("--parent", type=Path, default=P.parent.parent)
    a = p.parse_args()
    folder = a.parent / "issue-docs"
    if a.action == "logs":
        histories(a.parent / "issue-logs")
    if a.action == "prepare":
        assemble(folder)
    if a.action == "show":
        for n in a.ids:
            sample(load_one(folder, n, LIST), a.size)
    if a.action in ("verify", "finish"):
        verify(folder, a.start, a.action == "finish")
