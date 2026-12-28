"""Audit a full follow-up calendar, including analogies and rejected near misses."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from field_lab.history import git, show
from native_lab.bundle import require

from .archive import rank
from .constraints import labels
from .frame import OUT, PROJECTS, emit, iso, read
from .window import ids, patches, read_calendar

GRADES = ("direct", "analogy", "check", "miss", "none")


def key(event):
    return ("p" if event["project"] == "pytest" else "a") + event["position"]


def collect(rows):
    return {s: sum(len(ids(r[s])) for r in rows) for s in ["within", "file", "selection", "signal"]}


def also_search(source, calendar):
    """After initial review, inspect up to three more high lexical matches per origin."""
    result = {}
    for project in PROJECTS:
        candidates = {r["commit"]: r for r in calendar if r["project"] == project}
        corpus = {}
        for sha, p in patches(source, project):
            if sha not in candidates:
                continue
            changes = "\n".join(
                line[1:]
                for line in p["diff"].splitlines()
                if line.startswith(("+", "-")) and not line.startswith(("+++ ", "--- "))
            )
            corpus[key(candidates[sha])] = p["message"] + "\n" + changes
        selected = [g for g in labels() if read("frame")["rows"][g["case"] - 1]["project"] == project]
        for g in selected:
            i = g["case"]
            docs = {
                key(r): corpus[key(r)]
                for r in candidates.values()
                if i in ids(r["within"]) - ids(r["selection"]) - ids(r["signal"])
            }
            result[i] = [k for k, _ in rank(g["point"] + " " + g["check"], docs)[:3]]
    return result


def judgments():
    with (OUT / "logs-returns.csv").open(newline="") as f:
        return list(csv.DictReader(f))


def stats(source, rows, calendar):
    events = {key(r): r for r in calendar}
    require(len(calendar) == len(events), "Duplicate position")
    frame = read("frame")["rows"]
    require([int(row["case"]) for row in rows] == list(range(1, len(frame) + 1)), "Missing decisions")
    extra = also_search(source, calendar)
    returns = []
    screens = labels()
    for row, r, g in zip(rows, frame, screens, strict=True):
        i = r["case"]
        grade = row["grade"]
        require(grade in GRADES and (grade == "none") == (g["level"] == "none"), "Invalid assessment")
        require(row["reason"] and (row["event"] or grade == "none"), "Missing rationale")
        if grade == "none":
            continue
        ev = events[row["event"]]
        require(i in ids(ev["within"]) and r["project"] == ev["project"], f"Outside window {i}")
        if grade == "miss":
            continue
        repo = source / (r["project"] + ".git")
        c = ev["commit"]
        date = int(show(repo, "show", "-s", "--format=%ct", c))
        parent = show(repo, "rev-parse", c + "^1")
        distance = int(show(repo, "rev-list", "--first-parent", "--count", r["commit"] + ".." + parent))
        git(repo, "merge-base", "--is-ancestor", r["commit"], parent)
        require(row["parent"] and row["request"], "Missing parent or request review")
        if row["evidence"]:
            require(row["evidence"].startswith("https://github.com/" + r["repo"] + "/"), "Check link")
        anchors = {}
        for token in row["selections"].split():
            name, span = token.split(":")
            start, end = map(int, span.split("-"))
            lines = git(repo, "show", parent + ":" + name).decode().splitlines()
            require(0 < start <= end <= len(lines), "Missing evidence")
            anchors[token] = f"https://github.com/{r['repo']}/blob/{parent}/{name}#L{start}-L{end}"
        require(anchors, "Missing later evidence")
        returns.append(
            dict(
                **dict(row, case=i),
                level=g["level"],
                commit=c,
                at=iso(date),
                hours=round((date - r["stamp"]) / 3600, 2),
                before=parent,
                distance=distance,
                anchors=anchors,
                url=f"https://github.com/{r['repo']}/commit/{c}",
                shared_selection=i in ids(ev["selection"]),
                signal=i in ids(ev["signal"]),
            )
        )
    grouped = {}
    for project in PROJECTS:
        group = [r for r in calendar if r["project"] == project]
        origins = [r["case"] for r in frame if r["project"] == project]
        grouped[project] = dict(
            changes=len(group),
            origins=len(origins),
            **collect(group),
            levels=dict(Counter(screens[i - 1]["level"] for i in origins)),
            grades=dict(Counter(rows[i - 1]["grade"] for i in origins)),
        )
    return dict(
        groups=grouped,
        counts=collect(calendar),
        events=len(calendar),
        returns=returns,
        distinct=len({e["commit"] for e in returns}),
        extra=extra,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    result = stats(args.source, judgments(), read_calendar())
    emit("followup", result, args.verify)
    print(result["counts"], result["groups"])
