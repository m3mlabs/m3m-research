"""Reconstruct an earlier assignment from the pinned base. Keep this sensitivity separate."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from field_lab.history import git

from .audit import repository_tree, task_row, tokenizer
from .catalog import encode
from .sources import HERE, RAW, repositories
from .timeline import dated, load


def latest_ancestor(lines):
    """A merge's own timestamp may precede work on its second parent."""
    latest = {}
    for line in lines:
        rev, at, *parents = line.split()
        if rev in latest or any(p not in latest for p in parents):
            raise ValueError("Missing ancestry or inconsistent commit order")
        latest[rev] = max([int(at)] + [latest[p] for p in parents])
    return latest


def graph(repo, tip, group):
    nodes = git(repo, "log", "--topo-order", "--reverse", "--format=%H %ct %P", tip)
    latest = latest_ancestor(nodes.decode().splitlines())
    main = git(repo, "log", "--first-parent", "--reverse", "--format=%H %ct", tip)
    revs, times, high = [], [], []
    known = {r["landing"]: r["available"] for r in group if "available" in r}
    for line in main.decode().splitlines():
        sha, at = line.split()
        revs.append(sha)
        times.append(int(at))
        high.append(max(latest[sha], known.get(sha, 0), high[-1] if high else 0))
    return revs, times, high


def choose(target, history):
    revs, times, high = history
    start = target["start"]
    if target["base"] != revs[start] or target["base_time"] != times[start]:
        raise ValueError("Invalid first-parent base")
    new = start
    while new >= 0 and high[new] >= target["created"]:
        new -= 1
    data = dict(id=target["id"], original_max=high[start])
    if new < 0:
        return dict(data, state="no_ancestor")
    return dict(
        data,
        base=revs[new],
        base_time=times[new],
        start=new,
        cutoff_max=high[new],
        distance=start - new,
        state="original" if new == start else "rewound",
    )


def changed(target, names):
    # Equality on every input blob, mode and path, including additions from missing paths.
    paths = set(target["paths"] + target["test_paths"])
    return any(p == q or p.startswith(q + "/") or q.startswith(p + "/") for p in paths for q in names)


def adjust(target, record):
    if (
        record["id"] != target["id"]
        or record["state"] not in ("original", "rewound")
        or record["base_time"] > record["cutoff_max"]
        or record["cutoff_max"] >= target["created"]
        or record["start"] > target["start"]
    ):
        raise ValueError("No validated snapshot before PR opening")
    return dict(target, **{k: record[k] for k in ("base", "start", "base_time")})


def table(raw):
    return {r["id"]: r for r in map(json.loads, (raw / "opening.jsonl").read_text().splitlines())}


def assignments(raw, records):
    cuts = table(raw)
    if cuts.keys() != {t["id"] for t in dated(records)}:
        raise ValueError("Missing opening snapshot")
    for r in dated(records):
        if "audit" in cuts[r["id"]]:
            yield adjust(r, cuts[r["id"]])


def build(raw, path):
    previous = {
        r["id"]: r for r in map(json.loads, (raw / "archive-audit.jsonl").read_text().splitlines())
    }
    by_repo = defaultdict(list)
    for row in load(raw):
        by_repo[row["repo"]].append(row)
    tok = tokenizer(path)
    sizes = {}
    results = []
    for name, repo, tip in repositories(raw):
        group = by_repo[name]
        if not dated(group):
            continue
        history = graph(repo, tip, group)
        order = {k: i for i, k in enumerate(history[0])}
        docs = json.loads((raw / "events" / (name.replace("/", "__") + ".json")).read_text())
        for target in dated(group):
            record = choose(target, history)
            orig = previous[target["id"]]
            if record["state"] == "original":
                record["audit"] = orig
            if record["state"] == "rewound":
                listing = git(
                    repo,
                    "diff",
                    "--name-only",
                    "--no-renames",
                    "--no-ext-diff",
                    "--no-textconv",
                    "-z",
                    record["base"],
                    target["base"],
                )
                names = (
                    listing.decode("utf-8", "surrogateescape").rstrip("\0").split("\0") if listing else []
                )
                record["different_paths"] = len(names)
                if changed(target, names):
                    record["state"] = "changed_input"
                else:
                    c = adjust(target, record)
                    updated = task_row(c, group, docs, order, sizes, tok)
                    if updated["archive_tasks"] > orig["archive_tasks"]:
                        raise ValueError("An earlier cut should not reveal new work")
                    record["audit"] = dict(updated, **repository_tree(repo, c["base"]), vibe=orig["vibe"])
            results.append(record)
        if len(group) > 80:
            print(name, len(results), Counter(r["state"] for r in results), flush=True)
    if len(results) != len(previous) or {r["id"] for r in results} != previous.keys():
        raise ValueError("Inconsistent cohorts")
    (raw / "opening.jsonl").write_text("".join(encode(r) + "\n" for r in results))
    print(len(results), dict(Counter(r["state"] for r in results)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument(
        "--tokenizer", type=Path, default=HERE.parent / "models/Qwen4-35B-A3B-4bit/tokenizer.json"
    )
    a = p.parse_args()
    build(a.raw.resolve(), a.tokenizer)
