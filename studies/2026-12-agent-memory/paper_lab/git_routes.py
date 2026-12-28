"""Git alone on the exact reads from L. Store line attribution, never source text."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories

from .accumulation import text_ok
from .design import ROOT
from .score import lines

ROW = re.compile(rb"([a-f0-9]{40}) (\d+) (\d+)(?: \d+)?")
P = ROOT / "paper"


def extract(raw, body, start, end):
    owners = []
    expected = start
    for line in raw.split(b"\n"):
        match = ROW.fullmatch(line)
        if match:
            assert int(match[3]) == expected
            assert len(owners) == expected - start
            owners.append(match[1].decode())
        if line.startswith(b"\t"):
            assert len(owners) == expected - start + 1
            assert line[1:] == body[expected - 1], expected
            expected += 1
    assert expected == end + 1 and expected - start == len(owners)
    return owners


def probe(repo, record, span):
    path = span["path"]
    rev = record["commit"]
    assert text_ok(path) and re.fullmatch("[a-f0-9]{40}", rev)
    blob = git(repo, "show", f"{rev}:{path}")
    assert digest(blob) == span["sha"]
    body = blob.split(b"\n")
    if not body[-1]:
        body.pop()
    start, end = span["start"], min(len(body), span["end"])
    assert 1 <= start <= end
    raw = git(
        repo,
        "--literal-pathspecs",
        "blame",
        "--first-parent",
        "--no-textconv",
        "--porcelain",
        "-L",
        f"{start},{end}",
        rev,
        "--",
        path,
    )
    recent = (
        git(
            repo,
            "--literal-pathspecs",
            "log",
            "-5",
            "--first-parent",
            "--format=%H",
            rev,
            "--",
            path,
        )
        .decode()
        .splitlines()
    )
    assert 0 < len(recent) <= 5 and len(set(recent)) == len(recent)
    assert all(re.fullmatch("[a-f0-9]{40}", ref) for ref in recent)
    return dict(cell=span, length=len(body), owners=extract(raw, body, start, end), log=recent)


def main(out, workers):
    projects = [json.loads(t) for t in (P / "accumulation.jsonl").read_text().splitlines()]
    repos = {name: path.resolve() for name, path, _ in repositories(RAW)}
    out.mkdir(exist_ok=True, parents=True)

    def one(args):
        project, r = args
        f = out / (r["id"] + ".json")
        if not f.exists():
            result = dict(
                id=r["id"],
                rev=r["commit"],
                windows=[probe(repos[project], r, cell) for cell in r["cells"]],
            )
            f.write_text(json.dumps(result))
        data = json.loads(f.read_text())
        assert data["id"] == r["id"] and data["rev"] == r["commit"]
        assert [w["cell"] for w in data["windows"]] == r["cells"]
        return data

    jobs = [(proj["project"], r) for proj in projects for r in proj["readers"]]
    assert len(jobs) == 952
    with ThreadPoolExecutor(max_workers=workers) as pool:
        all_rows = []
        for row in pool.map(one, jobs):
            all_rows.append(row)
            if len(all_rows) % 100 == 0:
                print(len(all_rows), flush=True)
    assert sum(len(r["windows"]) for r in all_rows) == 1419
    lines(P / "git-routes.jsonl", sorted(all_rows, key=lambda r: r["id"]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--workers", type=int, choices=[1, 2], default=2)
    args = cli.parse_args()
    main(args.out, args.workers)
