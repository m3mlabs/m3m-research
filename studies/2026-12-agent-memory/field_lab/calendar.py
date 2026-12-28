"""Sample real work without conditioning on later edits. Keep following events evaluator-only."""

import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from .history import digest, git

START = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp())
END = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp())
WINDOW = 180 * 86400
# Every tip follows the last possible follow-up by at least four weeks.
TIPS = {
    "django": ("748ca0a146175c4868ece87f5e845a75416c30e3", ("django",)),
    "pytest": ("1b1375ff57b8c2f1d666306fee1fa81747156218", ("src/_pytest", "src/pytest")),
    "attrs": ("3d52548b7ee10586b49cfda2ea74099c8180e483", ("src/attr", "src/attrs")),
    "click": ("528fd7a798abe0077060c5720e13791a34167f66", ("src/click",)),
    "flask": ("ed1c9e953e2d67c0994e32e6c8d878291e36d4f7", ("src/flask",)),
    "black": ("bdd7fcd9396350b2887e22dec67072db3aeeeaa9", ("src/black",)),
}
UNUSED = ("black", "click", "flask")
HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.M)


def revise(origins, patch, sha):
    """Map exact added lines in earlier commits through zero-context changes."""
    updated, removed = {}, []
    pos = 1
    offset = 0
    for a, b, c, d in HUNK.findall(patch):
        old, new = int(b or 1), int(d or 1)
        head = int(a) + int(old == 0)
        start = int(c) + int(new == 0)
        if head < pos or start != head + offset:
            raise ValueError("Overlapping hunks or unexpected context")
        for n in range(pos, head):
            if n in origins:
                updated[n + offset] = origins[n]
        for n in range(head, head + old):
            if n in origins:
                removed.append((origins[n], n))
        for n in range(start, start + new):
            updated[n] = sha
        pos = head + old
        offset += new - old
    updated.update({n + offset: v for n, v in origins.items() if n >= pos})
    return updated, removed


def trace(folder, tip, prefixes):
    # Email is used only for in-process equality. Never export contributor data.
    raw = git(
        folder,
        "log",
        "--first-parent",
        "--reverse",
        f"--since-as-filter=@{START}",
        "--format=%H %ct %ae",
        tip,
    )
    order = {}
    for line in raw.splitlines():
        sha, stamp, author = line.decode(errors="replace").split(" ", 2)
        order[sha] = (int(stamp), author.strip().lower())
    if list(order.values())[-1][0] < END + WINDOW:
        raise ValueError("Calendar truncated")
    patches = git(
        folder,
        "log",
        "--first-parent",
        "--reverse",
        "--diff-merges=first-parent",
        "--full-history",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "-U0",
        "--format=%x1e%H",
        f"--since-as-filter=@{START}",
        tip,
        "--",
        *(f":(glob){p}/**/*.py" for p in prefixes),
    )
    changes = {}
    for block in patches.split(b"\x1e")[1:]:
        sha = block[:40].decode()
        files = {}
        for diff in block[40:].split(b"\ndiff --git ")[1:]:
            paths, _, body = diff.partition(b"\n")
            before, after = paths.split(b" b/", 1)
            if not before.startswith(b"a/") or before[2:] != after or b"Binary files" in body:
                raise ValueError(("Unexpected path or binary", sha, paths))
            files[after.decode()] = body
        if files:
            changes[sha] = files
    if not changes.keys() <= order.keys():
        raise ValueError("Change outside calendar")
    return order, changes


def follow(project, order, changes):
    origins = defaultdict(dict)
    previous = defaultdict(list)
    rows = {}
    for sha, (stamp, author) in order.items():
        edits = changes.get(sha, {})
        if START <= stamp < END:
            rows[sha] = dict(
                project=project,
                commit=sha,
                date=datetime.fromtimestamp(stamp, UTC).date().isoformat(),
                files=len(edits),
                added=0,
                first_file="",
                first_line="",
                path="",
                line="",
                different_author=False,
            )
        for path, patch in edits.items():
            for earlier in previous[path]:
                if 0 <= stamp - order[earlier][0] <= WINDOW and not rows[earlier]["first_file"]:
                    rows[earlier]["first_file"] = sha
            origins[path], removed = revise(origins[path], patch, sha)
            for earlier, n in removed:
                if earlier not in rows or not (0 <= stamp - order[earlier][0] <= WINDOW):
                    continue
                if not rows[earlier]["first_line"]:
                    rows[earlier].update(first_line=sha, path=path, line=n)
                if author and order[earlier][1] and author != order[earlier][1]:
                    rows[earlier]["different_author"] = True
            if sha in rows:
                previous[path].append(sha)
                rows[sha]["added"] += sum(v == sha for v in origins[path].values())
    return list(rows.values())


def choose(rows):
    """Fixed-size diagnostic strata. Selection has no access to the following edits."""

    def rank(s):
        return digest(("prospective-v1/" + s).encode())

    selected = []
    for project in UNUSED:
        for production, limit in [(True, 8), (False, 4)]:
            candidates = [
                r["commit"] for r in rows if r["project"] == project and bool(r["files"]) == production
            ]
            for sha in sorted(candidates, key=rank)[:limit]:
                selected.append(dict(project=project, commit=sha, production=production))
    return selected


def counts(rows):
    return {
        p: dict(
            total=len(part),
            production=sum(bool(r["files"]) for r in part),
            added=sum(bool(r["added"]) for r in part),
            same_path=sum(bool(r["first_file"]) for r in part),
            edited_line=sum(bool(r["first_line"]) for r in part),
            new_author=sum(bool(r["different_author"]) for r in part),
        )
        for p in TIPS
        if (part := [r for r in rows if r["project"] == p])
    }


def verify(folder, rows):
    """Cross-check each reported earliest overlap independently with first-parent blame."""
    for row in rows:
        if not row["first_line"]:
            continue
        n = row["line"]
        result = git(
            folder,
            "blame",
            "--first-parent",
            "--porcelain",
            "-L",
            f"{n},{n}",
            row["first_line"] + "^1",
            "--",
            row["path"],
        )
        if result.split()[0].decode() != row["commit"]:
            raise ValueError(("Line ancestry mismatch", row["commit"], row["path"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    rows = []
    for project, (tip, prefixes) in TIPS.items():
        folder = a.source / (project + ".git")
        data = follow(project, *trace(folder, tip, prefixes))
        verify(folder, data)
        print(counts(data), flush=True)
        rows.extend(data)
    a.out.mkdir(exist_ok=True, parents=True)
    with (a.out / "field-calendar.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (a.out / "field-sample.json").write_text(json.dumps(choose(rows), indent=2) + "\n")


if __name__ == "__main__":
    main()
