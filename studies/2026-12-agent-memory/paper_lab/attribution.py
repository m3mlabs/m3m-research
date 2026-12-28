"""V3. Collect first-parent Git attribution at the calendar's actual integrations."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories

from .accumulation import text_ok
from .collect import write
from .git_routes import ROW, P
from .score import lines

HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@", re.M)


def spans(hunks, length):
    groups = []
    for start, count in hunks:
        assert start >= bool(count) and start + count - bool(count) <= length
        after = start + count - bool(count)
        left, right = max(1, start + (not count) - 10), min(length, after + 10)
        if left > right:
            continue
        if groups and groups[-1][1] + 1 >= left:
            groups[-1][1] = max(groups[-1][1], right)
        else:
            groups.append([left, right])
    return groups


def attribute(repo, path, rev, content, intervals):
    if not intervals:
        return []
    args = [x for i, j in intervals for x in ("-L", f"{i},{j}")]
    raw = git(
        repo,
        "--literal-pathspecs",
        "blame",
        "--no-textconv",
        "--first-parent",
        "--porcelain",
        *args,
        rev,
        "--",
        path,
    )
    owned = {}
    waiting = None
    for line in raw.split(b"\n"):
        match = ROW.fullmatch(line)
        if match:
            assert waiting is None
            waiting = int(match[3]), match[1].decode()
        if line.startswith(b"\t"):
            n, owner = waiting
            assert content[n - 1] == line[1:] and n not in owned
            owned[n] = owner
            waiting = None
    assert waiting is None
    assert sorted(owned) == [n for i, j in intervals for n in range(i, j + 1)]
    runs = []
    for n in sorted(owned):
        owner = owned[n]
        if runs and runs[-1][1] + 1 == n and runs[-1][2] == owner:
            runs[-1][1] = n
        else:
            runs.append([n, n, owner])
    return runs


def collect(repo, path, parent, head):
    assert text_ok(path)
    patch = git(
        repo,
        "--literal-pathspecs",
        "diff",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "-U0",
        parent,
        head,
        "--",
        path,
    )
    assert patch and len(re.findall(rb"^diff --git ", patch, re.M)) == 1
    hunks = [[int(m[1]), int(m[2] or 1)] for m in HUNK.finditer(patch)]
    binary = bool(re.search(rb"^Binary files .* differ$", patch, re.M))
    assert not binary or not hunks
    old = (
        b""
        if b"\n--- /dev/null\n" in patch or not hunks
        else git(repo, "show", parent + ":" + path)
    )
    content = old.split(b"\n")
    if not content[-1]:
        content.pop()
    deletions = sum(n for _, n in hunks)
    if hunks:
        diff_body = patch[HUNK.search(patch).start() :].split(b"\n")
        assert deletions == sum(t.startswith(b"-") for t in diff_body)
        for match, (start, n) in zip(HUNK.finditer(patch), hunks):
            removed = [
                r[1:]
                for r in patch[match.end() :].split(b"\n@@ ", 1)[0].split(b"\n")
                if r.startswith(b"-")
            ]
            if n:
                assert removed == content[start - 1 : start - 1 + n], (path, start, n)
            else:
                assert not removed
    result = attribute(repo, path, parent, content, spans(hunks, len(content)))
    return dict(
        path=path,
        diff=digest(patch),
        blob=digest(old) if hunks else "",
        binary=binary,
        hunks=hunks,
        length=len(content) if hunks else None,
        deleted=deletions,
        runs=result,
    )


def order(repo, changes):
    heads = {r["head"]: r["id"] for r in changes}
    assert len(heads) == len(changes)
    refs = ("\n".join(heads) + "\n").encode()
    union = git(repo, "rev-list", "--first-parent", "--stdin", data=refs).decode().splitlines()
    newest = union[0]
    chain = git(repo, "rev-list", "--first-parent", "--reverse", newest).decode().splitlines()
    assert len(chain) == len(union) and heads.keys() <= set(chain)
    return {v: i for i, v in enumerate(x for x in chain if x in heads)}


def main(out, workers):
    projects = [json.loads(s) for s in (P / "changes.jsonl").read_text().splitlines()]
    repos = {n: r.resolve() for n, r, _ in repositories(RAW)}
    out.mkdir(exist_ok=True, parents=True)
    jobs = []
    for p in projects:
        repo = repos[p["project"]]
        positions = order(repo, p["changes"])
        for r in p["changes"]:
            assert r["tree"] == "checked"
            jobs.append((repo, r, positions[r["head"]]))
    assert len(jobs) == 952

    def one(job):
        repo, r, pos = job
        f = out / (r["id"] + ".json")
        if not f.exists():
            assert git(repo, "rev-parse", r["head"] + "^1").decode().strip() == r["parent"]
            paths = [collect(repo, path, r["parent"], r["head"]) for path in r["paths"]]
            write(
                f, dict(id=r["id"], position=pos, parent=r["parent"], head=r["head"], files=paths)
            )
        t = json.loads(f.read_text())
        assert all(t[k] == r[k] for k in ("id", "parent", "head")) and t["position"] == pos
        assert [o["path"] for o in t["files"]] == r["paths"]
        return t

    with ThreadPoolExecutor(max_workers=workers) as pool:
        result = []
        for row in pool.map(one, jobs):
            result.append(row)
            if len(result) % 100 == 0:
                print("Checked", len(result), flush=True)
    lines(P / "attribution.jsonl", sorted(result, key=lambda r: r["id"]))
    print("Jobs", len(result), "files", sum(len(t["files"]) for t in result))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--workers", type=int, choices=[1, 2], default=2)
    args = cli.parse_args()
    main(args.out, args.workers)
