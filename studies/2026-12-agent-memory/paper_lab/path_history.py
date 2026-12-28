"""Retrieve complete first-parent file histories for visited paths only."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from replay_lab.sources import RAW, repositories

from .accumulation import text_ok
from .git_routes import P
from .score import lines


def full_log(mirror, rev, path, head):
    assert text_ok(path) and re.fullmatch("[0-9a-f]{40}", rev)
    history = (
        git(mirror, "--literal-pathspecs", "log", "--first-parent", "--format=%H", rev, "--", path)
        .decode()
        .splitlines()
    )
    assert history[:5] == head
    assert len(set(history)) == len(history)
    assert all(re.fullmatch("[a-f0-9]{40}", h) for h in history)
    return history


def collect(out, workers):
    projects = [json.loads(t) for t in (P / "accumulation.jsonl").read_text().splitlines()]
    cases = {r["id"]: project["project"] for project in projects for r in project["readers"]}
    probes = [json.loads(t) for t in (P / "git-routes.jsonl").read_text().splitlines()]
    mirrors = {name: path.resolve() for name, path, _ in repositories(RAW)}
    out.mkdir(parents=True, exist_ok=True)

    def one(job):
        key = job["id"]
        mirror = mirrors[cases[key]]
        f = out / (key + ".json")
        if not f.exists():
            logs = {
                b["cell"]["path"]: full_log(mirror, job["rev"], b["cell"]["path"], b["log"])
                for b in job["windows"]
            }
            f.write_text(json.dumps(dict(id=key, rev=job["rev"], logs=logs)))
        r = json.loads(f.read_text())
        assert (key, job["rev"]) == (r["id"], r["rev"])
        assert len(r["logs"]) == len(job["windows"])
        assert all(r["logs"][w["cell"]["path"]][:5] == w["log"] for w in job["windows"])
        return r

    rows = []
    with ThreadPoolExecutor(max_workers=workers) as threads:
        for row in threads.map(one, probes):
            rows.append(row)
            if len(rows) % 100 == 0:
                print(len(rows), flush=True)
    assert len(rows) == len(cases) == 952
    lines(P / "path-history.jsonl", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", choices=[1, 2], type=int, default=2)
    args = parser.parse_args()
    collect(args.out, args.workers)
