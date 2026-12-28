"""Reconstruct the intersections of older decision programs and later repair attempts."""

import argparse
import textwrap
from collections import Counter
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from field_lab.history import git

from .adjudicate import identifier
from .choice_checks import END, START
from .choices import CHECKS
from .collect import write
from .effects import DEST, data
from .field_probes import obtain
from .local import packets
from .packets import tag
from .real import population
from .represent import historical_files, sections
from .score import get, lines
from .survival import eligible

PANELS = ("field", "local", "strong", "direct", "triage")


def source(n):
    return START + textwrap.indent(CHECKS[n], "    ") + END


def frame(items):
    by = {s["id"]: s for s in data("choices-reference") if s["tree"] == "accepted" and s["probe"]}
    assert {int(v["number"]) for v in by.values()} == CHECKS.keys()
    for key, item in sorted(items.items()):
        t = item["meta"]
        r = {
            k: t[k]
            for k in ("id", "repo", "created", "available", "landing", "base", "start", "end")
        }
        parts = sections(item)
        r.update(
            environment=list(item["environment"]),
            files=sorted(parts),
            forward=tag("".join(parts.values())),
            test=tag(item["spec"]["test_patch"]),
        )
        if key in by:
            n = int(by[key]["number"])
            probe = tag(source(n))
            assert probe == by[key]["probe"] and by[key]["rev"] == t["base"]
            r.update(number=n, probe=probe)
        yield r


def schedule(items, requests):
    for earlier in requests:
        if "probe" not in earlier:
            continue
        sources = set(earlier["files"])
        for now in requests:
            if not eligible(earlier, now):
                continue
            distance = now["start"] - earlier["end"]
            witness = git(items[now["id"]]["mirror"], "rev-parse", now["base"] + f"~{distance}")
            assert witness.strip().decode() == earlier["landing"]
            yield dict(
                earlier=earlier["id"],
                number=earlier["number"],
                id=now["id"],
                repo=now["repo"],
                probe=earlier["probe"],
                base=now["base"],
                intervening=distance,
                seconds=now["created"] - earlier["available"],
                shared=sorted(set(now["files"]) & sources),
            )


def touched(before, after):
    # Include both neighbors of an insertion and no invented source lines.
    a, b = before.splitlines(keepends=True), after.splitlines(keepends=True)
    if a == b:
        return []
    spans = []
    for op, left, right, _, _ in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if left == right:
            if not a:
                continue
            left, right = max(0, left - 1), min(len(a), right + 1)
        spans.append([left + 1, right])
    return spans


@lru_cache(maxsize=96)
def original(repo, base, path):
    # New field files may be absent in the original tree.
    assert not Path(path).is_absolute() and ".." not in Path(path).parts
    ls = git(repo, "ls-tree", "-z", "--name-only", base, "--", path)
    if not ls:
        return ""
    assert ls == path.encode() + b"\0"
    return git(repo, "show", base + ":" + path).decode()


def code_map(root, items, jobs):
    pack = packets(root / "real")[0]
    bodies = root / "after/bodies"
    bodies.mkdir(exist_ok=True, parents=True)
    unique = {}

    def register(k, files):
        sig = identifier(files)
        if (k, sig) not in unique:
            store = bodies / (sig + ".json")
            if store.exists():
                assert get(store) == files
            else:
                write(store, files)
            item = items[k]
            paths = {}
            for path, body in sorted(files.items()):
                prev = original(item["mirror"], item["meta"]["base"], path)
                if body != prev:
                    paths[path] = touched(prev, body)
            unique[k, sig] = dict(id=k, variant=sig, spans=paths)
        return sig

    rows = []
    for k in sorted(jobs):
        _, _, solution = historical_files(items[k])
        sig = register(k, solution)
        rows.append(
            dict(id=k, panel="reference", arm="accepted", copy=0, patch="", variant=sig, grade=1)
        )
    for name in PANELS:
        for r in data(name + "-repairs"):
            k = r["id"]
            if k not in jobs:
                continue
            used = dict(r, arm=r["reuse"]) if name == "field" and r["reuse"] else r
            files = obtain(used, name, root, pack[k], items[k])
            assert bool(files) == bool(r["patch"])
            variant = register(k, files) if files else ""
            rows.append(
                dict(
                    id=k,
                    panel=name,
                    arm=r["arm"],
                    copy=int(r["copy"]),
                    patch=r["patch"],
                    variant=variant,
                    grade=int(r["resolved"]),
                )
            )
    return rows, list(unique.values())


def main(root):
    items = population()
    requests = list(frame(items))
    links = list(schedule(items, requests))
    earlier = {r["earlier"] for r in links}
    jobs = Counter(r["id"] for r in links)
    assert len(jobs) == 121 and len(links) == 440 and len(earlier) == 24
    assert sum(bool(r["shared"]) for r in links) == 24
    assignments, changes = code_map(root, items, jobs)
    assert len({(r["panel"], r["id"], r["copy"], r["arm"]) for r in assignments}) == len(
        assignments
    )
    print("Assignments", Counter(r["panel"] for r in assignments), "variants", len(changes))
    print("Probes", sum(jobs[r["id"]] for r in changes), "on variants,", len(links), "before")
    print("Overlap", len({r["id"] for r in links if r["shared"]}), "jobs")
    for name, entries in zip(
        ("frame", "links", "inputs", "edits"), (requests, links, assignments, changes), strict=True
    ):
        lines(DEST / f"after-{name}.jsonl", entries)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    main(p.parse_args().root.resolve())
