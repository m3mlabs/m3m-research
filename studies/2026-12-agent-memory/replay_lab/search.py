"""Initial issue query over the same historical documents exposed by the offline exporter."""

import argparse
import json
from collections import defaultdict
from math import comb
from pathlib import Path
from statistics import mean

from log_lab.archive import rank

from .catalog import encode
from .session import archive
from .sources import RAW
from .timeline import dated, load


def retrieve(target, group, events):
    files, prior = archive(group, events, target)
    (issue,) = [e for e in events[target["id"]] if e["kind"] == "issue"]
    query = issue["title"] + "\n" + issue["body"]
    docs = {name: content for name, content in files.items() if name.startswith("worklog/")}
    mapping = {f"worklog/{r['landing']}.txt": r["id"] for r in prior}
    if docs.keys() != mapping.keys():
        raise ValueError("Inconsistent search corpus")
    chronological = sorted(prior, key=lambda r: (-r["available"], r["landing"]))
    return dict(
        id=target["id"],
        n=len(prior),
        bm25=[mapping[p] for p, s in rank(query, docs)] if docs else [],
        recent=[p["id"] for p in chronological],
    )


def random_hit(size, n_good, depth):
    k = min(size, depth)
    return 1 - comb(size - n_good, k) / comb(size, k)


def measure(row, lead, receipt):
    targets = {w["previous"] for w in lead["witnesses"]}
    if (
        not (row["id"] == lead["id"] == receipt["id"])
        or row["n"] != receipt["archive_tasks"]
        or len(set(row["bm25"])) != row["n"]
        or len(row["bm25"]) != row["n"]
        or len(row["recent"]) != row["n"]
        or set(row["bm25"]) != set(row["recent"])
        or not targets.issubset(row["bm25"])
    ):
        raise ValueError("Invalid target or ranking")

    def first(ids):
        return next((j for j, key in enumerate(ids, 1) if key in targets), None)

    return dict(
        id=row["id"],
        project=lead["repo"],
        archive=row["n"],
        targets=len(targets),
        partition=receipt["partition"],
        explicit=bool(receipt["prompt_refs"]),
        bm25=first(row["bm25"]),
        recent=first(row["recent"]),
    )


def report(rows):
    cohort = [r for r in rows if r["targets"] and r["archive"] >= 20]

    def score(pool, depth):
        repositories = defaultdict(list)
        for r in pool:
            repositories[r["project"]].append(r)
        result = dict(n=len(pool), projects=len(repositories))
        for method in ("bm25", "recent"):
            result[method] = sum(r[method] <= depth for r in pool)
            result["project_" + method] = (
                round(mean(mean(int(r[method] <= depth) for r in v) for v in repositories.values()), 5)
                if pool
                else None
            )
        result["random_expected"] = round(
            sum(random_hit(r["archive"], r["targets"], depth) for r in pool), 3
        )
        result["project_random"] = (
            round(
                mean(
                    mean(random_hit(r["archive"], r["targets"], depth) for r in v)
                    for v in repositories.values()
                ),
                5,
            )
            if pool
            else None
        )
        result["both"] = sum(max(r["recent"], r["bm25"]) <= depth for r in pool)
        return result

    groups = {
        "all": cohort,
        "referenced": [r for r in cohort if r["explicit"]],
        "unreferenced": [r for r in cohort if not r["explicit"]],
    }
    for name in ("screen", "development", "reserve"):
        groups[name] = [r for r in cohort if r["partition"] == name]
    return {name: {str(k): score(group, k) for k in (1, 5, 10)} for name, group in groups.items()}


def build(raw, opening=False):
    prefix = "opening-" if opening else ""
    records = load(raw)
    if opening:
        from .opening import assignments, table

        snaps = {r["id"]: r for r in assignments(raw, records)}
    groups = defaultdict(list)
    for r in records:
        groups[r["repo"]].append(r)
    outputs = []
    for repo, group in groups.items():
        events = json.loads((raw / "events" / (repo.replace("/", "__") + ".json")).read_text())
        for r in dated(group):
            if opening:
                if r["id"] not in snaps:
                    continue
                r = snaps[r["id"]]
            outputs.append(retrieve(r, group, events))
        if len(group) > 100:
            print(repo, len(outputs), flush=True)
    # Open evaluator labels only after every ranking has been saved.
    (raw / (prefix + "rankings.jsonl")).write_text("".join(encode(r) + "\n" for r in outputs))

    def read(name):
        return {r["id"]: r for r in map(json.loads, (raw / (name + ".jsonl")).read_text().splitlines())}

    leads = read(prefix + "leads")
    info = (
        {k: v["audit"] for k, v in table(raw).items() if "audit" in v}
        if opening
        else read("archive-audit")
    )
    if len(outputs) != len(leads) or not (
        read(prefix + "rankings").keys() == leads.keys() == info.keys()
    ):
        raise ValueError("Missing task")
    rows = [measure(r, leads[r["id"]], info[r["id"]]) for r in outputs]
    (raw / (prefix + "query-hits.jsonl")).write_text("".join(encode(r) + "\n" for r in rows))
    summary = report(rows)
    (raw / (prefix + "search.json")).write_text(encode(summary) + "\n")
    print(encode(summary["all"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--opening", action="store_true")
    args = parser.parse_args()
    build(args.raw, args.opening)
