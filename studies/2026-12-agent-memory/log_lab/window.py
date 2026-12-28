"""Produce an auditable list of all follow-up events, independent of which ones qualify."""

import argparse
import csv
import json
import re
from pathlib import Path

from field_lab.calendar import START, TIPS
from field_lab.history import digest, git
from forward_lab.metrics import csv_text
from forward_lab.window import follow, history
from native_lab.bundle import require

from .constraints import labels
from .frame import OUT, PROJECTS, read


def patches(source, project):
    raw = git(
        source / (project + ".git"),
        "log",
        "--first-parent",
        "--diff-merges=first-parent",
        "--no-renames",
        "--no-textconv",
        "--no-ext-diff",
        "--format=%x1e%H%x1f%B%x1f",
        "-p",
        "-U0",
        f"--since-as-filter=@{START}",
        TIPS[project][0],
    )
    for block in raw.decode(errors="replace").split("\x1e")[1:]:
        sha, msg, patch = block.split("\x1f", 2)
        yield sha, dict(message=msg, diff=patch)


def id_list(matches):
    return " ".join(str(i) for i in sorted(matches))


def ids(value):
    return set(map(int, value.split()))


def positions(value):
    return {x.split(":")[0] for x in value.split()}


def classify(event, patch, grades):
    changed = "\n".join(
        line[1:]
        for line in patch["diff"].splitlines()
        if line.startswith(("+", "-")) and not line.startswith(("+++ ", "--- "))
    )
    material = [patch["message"], "\n".join(event["paths"]), changed]
    signals = set()
    selected = set()
    for i in event["prior"]:
        rule, where = grades[i]
        if where.intersection(event["paths"]):
            selected.add(i)
        if any(rule.search(s) for s in material):
            signals.add(i)
    return id_list(signals), id_list(selected)


def generate(source, local=None):
    starts = read("frame")["rows"]
    grades = {g["case"]: (re.compile(g["signals"], re.I), positions(g["where"])) for g in labels()}
    if local:
        local.mkdir(exist_ok=True)
    for project in PROJECTS:
        pool = {r["case"]: r["commit"] for r in starts if r["project"] == project}
        changes = dict(patches(source, project))
        for item in follow(list(history(source, project)), pool):
            revision = item["commit"]
            patch = changes[revision]
            require(patch["message"].startswith(item["title"]), "Unexpected commit")
            signal, selection = classify(item, patch, grades)
            if local:
                (local / (revision + ".json")).write_text(json.dumps(dict(**item, **patch)))
            yield dict(
                project=project,
                position=item["position"],
                commit=revision,
                date=item["date"],
                title=item["title"],
                within=id_list(item["prior"]),
                file=id_list(item["shared"]),
                selection=selection,
                signal=signal,
                diff=digest(patch["diff"].encode()),
            )


def read_calendar(out=OUT):
    with (out / "logs-calendar.csv").open(newline="") as f:
        return list(csv.DictReader(f))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--local", type=Path)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    rows = list(generate(a.source, a.local))
    file = OUT / "logs-calendar.csv"
    if a.verify:
        require(file.read_text() == csv_text(rows), "Changed calendar")
    else:
        file.write_text(csv_text(rows))
    for name in PROJECTS:
        group = [r for r in rows if r["project"] == name]
        print(
            name,
            len(group),
            {k: sum(len(ids(r[k])) for r in group) for k in ["within", "file", "selection", "signal"]},
        )
