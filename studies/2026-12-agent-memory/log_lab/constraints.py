"""Attach dated public evidence and exact earlier tree ranges to the blinded screen."""

import argparse
import csv
import re
from collections import Counter
from pathlib import Path

from field_lab.history import digest, git
from native_lab.bundle import require

from .frame import OUT, emit, read

LEVELS = ("stated", "git", "behavior", "thread", "none")


def labels(out=OUT):
    with (out / "logs-origins.csv").open(newline="") as f:
        return [dict(r, case=int(r["case"])) for r in csv.DictReader(f)]


def support(r, grade, dated):
    require(grade["case"] == r["case"] == dated["case"], "Misaligned evidence")
    docs = [d for d in dated["documents"] if d["status"] == "in"]
    ids = [int(value) for value in grade["evidence"].split()]
    require(ids and all(1 <= k <= len(docs) for k in ids), "No contemporaneous source")
    require(grade["level"] in LEVELS and all(grade.values()), "Invalid grade")
    require(not re.search(grade["signals"], "", re.I), "Vacuous future filter")
    return [docs[k - 1]["url"] for k in ids]


def ranges(source, r, grade):
    repo = source / (r["project"] + ".git")
    for loc in grade["where"].split():
        name, span = loc.rsplit(":", 1)
        first, *second = map(int, span.split("-"))
        last = second[0] if second else first
        sha = r["commit"]
        data = git(repo, "show", sha + ":" + name).decode().splitlines()
        require(0 < first <= last <= len(data), "Unknown selection")
        region = "\n".join(data[first - 1 : last])
        require(region.strip(), "Blank selection")
        link = f"https://github.com/{r['repo']}/blob/{sha}/{name}#L{first}"
        yield dict(
            selection=loc,
            url=link + (f"-L{last}" if last > first else ""),
            sha256=digest(region.encode()),
        )


def screen(source):
    rows = []
    for r, grade, docs in zip(read("frame")["rows"], labels(), read("sources")["rows"], strict=True):
        rows.append(
            dict(
                case=r["case"],
                project=r["project"],
                pr=r["pr"],
                cutoff=docs["cutoff"],
                level=grade["level"],
                urls=support(r, grade, docs),
                locations=list(ranges(source, r, grade)),
            )
        )
    return dict(
        rows=rows,
        counts={
            name: dict(Counter(r["level"] for r in rows if r["project"] == name))
            for name in ["pytest", "attrs"]
        },
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    data = screen(a.source)
    emit("constraints", data, a.verify)
    print(data["counts"])
