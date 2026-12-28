"""Draw the discussion sample without reading subsequent events or review content."""

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from field_lab.calendar import END, START, TIPS
from field_lab.history import digest, git
from native_lab.bundle import require

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
PROJECTS = {"pytest": ("pytest-dev/pytest", 24), "attrs": ("python-attrs/attrs", 12)}
PR = re.compile(r"\(#([0-9]+)\)(?:\s|$)|^Merge (?:pull request )?#([0-9]+)\b")
SEED = "searchable-history.2026-12-22.v1."


def read(name, out=OUT):
    return json.loads((out / f"logs-{name}.json").read_text())


def emit(name, data, verify, out=OUT):
    target = out / f"logs-{name}.json"
    body = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if verify:
        require(body == target.read_text(), f"Changed {target.name}")
    else:
        target.write_text(body)


def iso(stamp):
    return datetime.fromtimestamp(stamp, UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_pr(title):
    found = PR.findall(title)
    if len(found) != 1:
        return None
    return int(found[0][0] or found[0][1])


def production(path, project):
    return path.endswith(".py") and any(path.startswith(p + "/") for p in TIPS[project][1])


def origins(source, project):
    repo = source / (project + ".git")
    data = git(
        repo,
        "log",
        "--first-parent",
        "--reverse",
        "--diff-merges=first-parent",
        "--name-only",
        "--no-renames",
        "--no-ext-diff",
        "--format=%x1e%H%x09%ct%x09%s",
        f"--since-as-filter=@{START}",
        f"--until=@{END - 1}",
        TIPS[project][0],
    )
    for block in data.decode().split("\x1e")[1:]:
        head, *names = block.splitlines()
        sha, date, title = head.split("\t", 2)
        stamp = int(date)
        paths = [p for p in names if production(p, project)]
        if not paths or not START <= stamp < END:
            continue
        yield dict(
            project=project,
            repo=PROJECTS[project][0],
            pr=parse_pr(title),
            commit=sha,
            stamp=stamp,
            merged=iso(stamp),
            paths=paths,
            title=title,
        )


def draw(source):
    result = []
    counts = {}
    for p, (_, limit) in PROJECTS.items():
        frame = list(origins(source, p))
        candidates = [r for r in frame if r["pr"]]
        counts[p] = [len(frame), len(candidates), limit]
        ranked = sorted(candidates, key=lambda r: digest((SEED + r["commit"]).encode()))
        require(len(ranked) >= limit, "Short frame")
        for r in ranked[:limit]:
            r.update(case=len(result) + 1)
            result.append(r)
    require(len({(r["project"], r["pr"]) for r in result}) == len(result), "Duplicate request")
    return dict(counts=counts, seed=SEED, rows=result)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, type=Path)
    ap.add_argument("--verify", action="store_true")
    opts = ap.parse_args()
    frame = draw(opts.source)
    emit("frame", frame, opts.verify)
    print(frame["counts"])
    for row in frame["rows"]:
        print(row["case"], row["pr"], row["title"][:100])
