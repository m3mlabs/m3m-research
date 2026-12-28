"""Find Python test files and definitions in each historical change. No imports."""

import argparse
import ast
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git

from .collect import write
from .effects import DEST, lines_of
from .real import population
from .score import get, lines

ADDED = re.compile(rb"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.M)


def declarations(items, ranges, prefix=""):
    for n in items:
        if isinstance(n, ast.ClassDef):
            yield from declarations(n.body, ranges, prefix + n.name + "::")
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
            start = min([n.lineno] + [d.lineno for d in n.decorator_list])
            if any(max(a, start) <= min(a + k - 1, n.end_lineno) for a, k in ranges):
                yield [prefix + n.name, start, n.end_lineno]


def examine(repo, rev, prior, path, deleted):
    args = (
        ["diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", prior, rev]
        if prior
        else [
            "diff-tree",
            "--root",
            "--no-color",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            "-r",
            "-p",
            "-U0",
            rev,
        ]
    )
    patch = git(repo, "--literal-pathspecs", *args, "--", path)
    ranges = [[int(m[1]), int(m[2] or 1)] for m in ADDED.finditer(patch) if int(m[2] or 1)]
    out = dict(path=path, diff=digest(patch), ranges=ranges, functions=[])
    if deleted:
        assert not ranges
        return dict(**out, status="deleted")
    raw = git(repo, "show", rev + ":" + path)
    out["blob"] = digest(raw)
    if len(raw) > 8 * 1024**2:
        return dict(**out, status="size")
    try:
        tree = ast.parse(raw)
    except (SyntaxError, ValueError, RecursionError, UnicodeError) as e:
        return dict(**out, status=type(e).__name__)
    out["functions"] = list(declarations(tree.body, ranges))
    return dict(**out, status="parsed")


def inspect(mirror, name, rev):
    assert re.fullmatch("[a-f0-9]{40}", rev)
    metadata = git(mirror, "rev-list", "--parents", "-1", rev).decode().strip().split()
    assert metadata[0] == rev
    prior = metadata[1] if len(metadata) > 1 else ""
    span = [prior, rev] if prior else ["--root", rev]
    raw = git(
        mirror, "diff-tree", "--no-commit-id", "--no-renames", "-r", "--name-status", "-z", *span
    )
    names = raw.decode().split("\0")
    assert len(names) % 2 == 1 and not names[-1]
    selected = []
    for status, path in zip(names[::2][:-1], names[1::2], strict=True):
        base = path.split("/")[-1]
        if not (base.endswith(".py") and (base.startswith("test_") or base.endswith("_test.py"))):
            continue
        selected.append(examine(mirror, rev, prior, path, status == "D"))
    return dict(repo=name, head=rev, parent=prior, source=digest(raw), files=selected)


def targets():
    table = {r["id"]: r["repo"] for r in lines_of("after-frame")}
    needed = {(table[r["id"]], r["commit"]) for r in lines_of("sequence-links")}
    for job in lines_of("test-routes"):
        for f in job["files"]:
            needed.update((table[job["id"]], s) for s in f["recent"])
            needed.update((table[job["id"]], v[2]) for v in f["runs"])
    return sorted(needed)


def main(root, workers, check):
    items = population()
    repos = {item["meta"]["repo"]: item["mirror"] for item in items.values()}
    folder = root / "test-origins"
    folder.mkdir(exist_ok=True)
    needed = targets()
    print("Needed", len(needed), flush=True)

    def run(key):
        name, rev = key
        path = folder / (rev + ".json")
        if check or not path.exists():
            result = inspect(repos[name], name, rev)
            if path.exists():
                assert get(path) == result
            else:
                write(path, result)
        saved = get(path)
        assert saved["repo"] == name and saved["head"] == rev
        return saved

    out = []
    with ThreadPoolExecutor(workers) as pool:
        for i, row in enumerate(pool.map(run, needed), 1):
            out.append(row)
            if i % 200 == 0 or i == len(needed):
                print(i, "of", len(needed), flush=True)
    lines(DEST / "test-origins.jsonl", out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    main(args.root.resolve(), args.workers, args.check)
