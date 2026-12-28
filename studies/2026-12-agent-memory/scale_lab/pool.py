"""Size the pool of potential reader assignments. No agent, network, or private source."""

import argparse
import csv
import io
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from field_lab.calendar import HUNK, revise
from field_lab.cases import HISTORIES
from field_lab.history import digest, git
from native_lab.bundle import require

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
TIPS = {
    "attrs": ("35eb9d15f8ed9523426c4179016e82fb40b29ea0", ("src/attr/", "src/attrs/")),
    "black": ("c518f0f3ee40638905451910a193891d7d969e77", ("src/black/", "black.py")),
    "click": ("656c391b60c93f2cb052967f7e9c66a8d678900d", ("src/click/", "click/")),
    "django": ("75c356457b9c742933124e6dc2eb7422135c5c30", ("django/",)),
    "flask": ("49943b5a94413a530761350f04e896f76e8d620e", ("src/flask/",)),
    "pytest": ("1ea3d2a3d4b1d1f58907e2764291d3149d44c242", ("src/_pytest/", "src/pytest/")),
    "pytest-xdist": ("826abc766a86e7e3a4b9ebc39941a71a61d8c279", ("src/xdist/", "xdist/")),
}
WARMUP = int(datetime(2019, 1, 1, tzinfo=UTC).timestamp())
DAY = 86400
START = "2021-01-01"
STOP = "2026-10-01"
OLD = set()
for item in HISTORIES.values():
    OLD.update((item.earlier, item.proposal, item.correction, item.comparison, *item.plugin))
HEAD = re.compile(r"\b[0-9a-f]{8,40}\b")
ISSUE = re.compile(r"(?<![\w/])#([1-9][0-9]{1,6})\b")
TEST = re.compile(r"^(?:tests|testing)/(?:.*/)?(?:tests?|test_.+|.+_test)\.py$")


def period(day, rev):
    if not START <= day < STOP:
        return None
    if "2024-01-01" <= day < "2025-07-01" or rev in OLD:
        return "set_aside"
    return "older" if day < "2024-01-01" else "recent"


def qualifies(stamp, earlier):
    return 7 * DAY <= stamp - earlier <= 365 * DAY


def code(path, roots):
    return path.endswith(".py") and any(
        path.startswith(root) if root.endswith("/") else path == root for root in roots
    )


def changes(repo, tip, roots):
    opts = [
        "log",
        "--first-parent",
        "--reverse",
        "--no-renames",
        "--diff-merges=first-parent",
        "--no-ext-diff",
        "--no-textconv",
        f"--since-as-filter=@{WARMUP}",
    ]
    # The first pass counts the full calendar and avoids path-limited parent rewriting.
    index = git(repo, *opts, "--format=%x1e%H%x1f%P%x1f%ct%x1f%B%x1f", "--name-only", tip)
    events = {}
    for block in index.split(b"\x1e")[1:]:
        rev, parents, time, msg, files = block.decode(errors="replace").split("\x1f", 4)
        require(len(rev) == 40 and rev not in events, "Unexpected header")
        paths = set(files.splitlines())
        production = {f for f in paths if code(f, roots)}
        stamp = int(time)
        events[rev] = dict(
            stamp=stamp,
            day=datetime.fromtimestamp(stamp, UTC).date().isoformat(),
            parent=parents.split()[0],
            paths=production,
            tests=any(TEST.match(f) for f in paths),
            issues=set(ISSUE.findall(msg)),
            references=HEAD.findall(msg),
        )
    require(events[tip]["day"] >= STOP, "Incomplete window")
    paths = [":(glob)" + s + "**/*.py" if s.endswith("/") else s for s in roots]
    changes = git(repo, *opts, "--full-history", "--format=%x1e%H", "-U0", tip, "--", *paths)
    patches = {}
    for block in changes.split(b"\x1e")[1:]:
        rev = block[:40].decode()
        require(rev in events and rev not in patches, "Check path history")
        result = {}
        for chunk in block[40:].split(b"\ndiff --git ")[1:]:
            names, _, body = chunk.partition(b"\n")
            left, _, right = names.partition(b" b/")
            require(left.startswith(b"a/") and left[2:] == right and b"Binary files " not in body, "Path")
            result[right.decode()] = body
        patches[rev] = result
    for rev, event in events.items():
        files = patches.get(rev, {})
        require(files.keys() == event["paths"], f"Missing patch {rev}")
        yield rev, event, files


def transform(previous, patch, rev, times):
    """Track nonblank lines. A replacement hunk can pass one earlier witness to its new lines."""
    updated, _ = revise(previous, patch, None)
    hunks = list(HUNK.finditer(patch))
    hits = []
    for i, h in enumerate(hunks):
        a, b, c, d = h.groups()
        n = int(b or 1)
        end = hunks[i + 1].start() if i + 1 < len(hunks) else len(patch)
        lines = [s[1:] for s in patch[h.end() : end].split(b"\n") if s.startswith(b"+")]
        require(len(lines) == int(d or 1), "Unexpected hunk body")
        local = []
        for line in range(int(a), int(a) + n):
            if line not in previous:
                continue
            prior, older, old_line = previous[line]
            if qualifies(times[rev], times[prior]):
                hits.append((prior, line, older, old_line))
                local.append((prior, line))
        # The changed old and new lines share a hunk. They need not mean the same thing.
        witness = max(local, key=lambda e: (times[e[0]], e[0], -e[1]), default=("", 0))
        for line, content in enumerate(lines, int(c)):
            if content.strip():
                updated[line] = (rev, *witness)
            else:
                del updated[line]
    return updated, hits


def rows(project, history):
    tracked = defaultdict(dict)
    times = {}
    files = defaultdict(list)
    issues = defaultdict(list)
    short = defaultdict(list)
    for rev, e, changeset in history:
        t = times[rev] = e["stamp"]
        group = period(e["day"], rev)
        hits = []
        common = set()
        for path, patch in changeset.items():
            tracked[path], matches = transform(tracked[path], patch, rev, times)
            hits.extend((path, *match) for match in matches)
            common.update(h for h in files[path] if qualifies(t, times[h]))
            files[path].append(rev)
        if not changeset:
            continue
        related = {r for k in e["issues"] for r in issues[k] if qualifies(t, times[r])}
        for key in e["references"]:
            prior = [r for r in short[key[:8]] if r.startswith(key)]
            if len(prior) == 1 and qualifies(t, times[prior[0]]):
                related.add(prior[0])
        for k in e["issues"]:
            issues[k].append(rev)
        short[rev[:8]].append(rev)
        if not group:
            continue
        path, prior, line, older, old_line = min(
            hits, key=lambda m: (not m[3], -times[m[1]], m), default=("", "", 0, "", 0)
        )
        yield dict(
            period=group,
            project=project,
            day=e["day"],
            commit=rev,
            parent=e["parent"],
            paths=len(changeset),
            test=int(e["tests"]),
            numbered=int(bool(e["issues"])),
            prior_files=int(bool(common)),
            reference=int(bool(related)),
            cross_file=int(bool(related - common)),
            witness=path,
            prior=prior,
            line=line,
            older=older,
            old_line=old_line,
        )


def tally(items):
    return dict(
        changes=len(items),
        tests=sum(r["test"] for r in items),
        numbered_tests=sum(r["numbered"] * r["test"] for r in items),
        same_file=sum(r["prior_files"] for r in items),
        same_line=sum(bool(r["prior"]) for r in items),
        three_step=sum(bool(r["older"]) for r in items),
        three_step_tests=sum(r["test"] for r in items if r["older"]),
        reference=sum(r["reference"] for r in items),
        cross_file=sum(r["cross_file"] for r in items),
    )


def summarize(items):
    out = {}
    for group in ("older", "set_aside", "recent"):
        subset = [r for r in items if r["period"] == group]
        out[group] = {p: tally([r for r in subset if r["project"] == p]) for p in TIPS}
        out[group]["total"] = tally(subset)
    return out


def export(items, verify):
    file = io.StringIO()
    writer = csv.DictWriter(file, fieldnames=items[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(items)
    text = file.getvalue()
    summary = dict(tips=TIPS, sha256=digest(text.encode()), by_period=summarize(items))
    for name, body in [("csv", text), ("json", json.dumps(summary, indent=2, sort_keys=True) + "\n")]:
        path = OUT / ("scale-pool." + name)
        if verify:
            require(path.read_text() == body, "Pool changed")
        else:
            path.write_text(body)
    return summary


def load():
    path = OUT / "scale-pool.csv"
    info = json.loads((OUT / "scale-pool.json").read_text())
    require(info["sha256"] == digest(path.read_bytes()), "Study frame changed")
    with path.open(newline="") as f:
        items = list(csv.DictReader(f))
    require(len(items) == len({r["commit"] for r in items}), "Duplicate event")
    for item in items:
        for field in (
            "test",
            "paths",
            "numbered",
            "prior_files",
            "reference",
            "cross_file",
            "line",
            "old_line",
        ):
            item[field] = int(item[field])
        require(period(item["day"], item["commit"]) == item["period"], "Misclassified calendar")
    export(items, True)
    return items


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT / ".cache/public")
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    items = []
    for project, (tip, roots) in TIPS.items():
        part = list(rows(project, changes(args.source / (project + ".git"), tip, roots)))
        print(project, len(part), flush=True)
        items.extend(part)
    results = export(items, args.verify)
    for group, info in results["by_period"].items():
        print(group, info["total"])
