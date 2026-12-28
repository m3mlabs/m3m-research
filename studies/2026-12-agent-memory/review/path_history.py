"""Compare explicit discovery with the age and breadth of historical paths."""

import argparse
import csv
import io
import re
from collections import defaultdict

if __package__:
    from .portfolios import P, distribution, emit, encode, read, read_all
else:
    from portfolios import P, distribution, emit, encode, read, read_all

LIMITS = [5, 20, 100, None]
KINDS = ["history", "catalog"]
ROUTES = [f"{kind}_{depth or 'all'}" for kind in KINDS for depth in LIMITS] + ["file_index"]
SURFACES = ["automatic", "regional", "file"]


def by_rank(logs):
    best = {}
    for log in logs:
        for i, ref in enumerate(log, 1):
            best[ref] = min(i, best.get(ref, i))
    return best


def union(rows):
    return set().union(*rows)


def csv_body(rows):
    s = io.StringIO()
    w = csv.DictWriter(s, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return s.getvalue()


def report(items):
    table = {}
    for method in ROUTES:
        comparison = {}
        for surface in SURFACES:
            missing, extra = ([], [])
            for row in items:
                if row[surface] and not row[method]:
                    extra.append(row)
                if row[method] and not row[surface]:
                    missing.append(row)
            comparison[surface] = dict(
                extra=len(extra),
                extra_jobs=len({r["id"] for r in extra}),
                index_only=len(missing),
                index_only_jobs=len({r["id"] for r in missing}),
                shared=sum(r[method] and r[surface] for r in items),
            )
        table[method] = comparison
    return dict(
        n=len(items),
        jobs=len({r["id"] for r in items}),
        coverage={m: sum(r[m] for r in items) for m in ROUTES + SURFACES},
        contrast=table,
    )


def run():
    writers, readers, pairs, calendar = read_all(read(P / "accumulation.jsonl"), True)
    logs = read(P / "path-history.jsonl")
    cells = read(P / "git-routes.jsonl")
    links = {(r["id"], r["earlier"]): r for r in read(P / "git-route-coverage.csv")}
    assert len(logs) == len(cells) == len(readers) == 952
    assert len(pairs) == len(links) == 19398
    assert {w["id"] for w in logs} == set(readers)
    measures = defaultdict(list)
    ranks = {}
    paths = {k: {x.rsplit(":", 1)[0] for x in w["wider"]["registered"]} for k, w in writers.items()}
    for item, view in zip(logs, cells):
        key = view["id"]
        assert item["id"] == key and item["rev"] == view["rev"] == readers[key]["commit"]
        files = item["logs"]
        assert len(files) == len(view["windows"])
        for win in view["windows"]:
            history = files[win["cell"]["path"]]
            assert history[:5] == win["log"]
            assert len(set(history)) == len(history)
            assert all(re.fullmatch("[0-9a-f]{40}", v) for v in history)
        registered = {writers[k]["commit"] for k in calendar[key]["prior"]}
        index = {k for k in calendar[key]["prior"] if paths[k].intersection(files)}
        raw = list(files.values())
        catalog = [[rev for rev in file if rev in registered] for file in raw]
        ranks[key] = by_rank(raw), by_rank(catalog), index
        measures["file_index"].append(len(index))
        for name, data in zip(KINDS, (raw, catalog)):
            for depth in LIMITS:
                count = len(union([history[:depth] for history in data]))
                measures[f"{name}_{depth or 'all'}"].append(count)
    out = []
    for r in pairs:
        key, slot = r["id"], r["slot"]
        old = links[key, r["prior"]]
        raw, catalog, index = ranks[key]
        rev = writers[slot]["commit"]
        large, small = raw.get(rev), catalog.get(rev)
        if large is None:
            assert small is None
        else:
            assert small is not None and large >= small > 0
        assert bool(int(old["recent"])) == bool(large and large <= 5)
        remnant = bool(r["wider"]["lookup"] and not int(old["also_recent"]))
        row = dict(
            id=key,
            earlier=r["prior"],
            project=r["project"],
            automatic=int(r["wider"]["read"]),
            regional=int(r["wider"]["lookup"]),
            file=int(r["wider"]["full"]),
            marked=int(r["target"]),
            assessed=int(bool(old["label"])),
            conclusion=old["label"],
            residual=int(remnant),
            path_depth=large,
            catalog_depth=small,
            file_index=int(slot in index),
        )
        for kind, n in zip(KINDS, (large, small)):
            for depth in LIMITS:
                row[f"{kind}_{depth or 'all'}"] = int(bool(n and (not depth or n <= depth)))
        out.append(row)
    groups = {
        "all": out,
        "marked": [r for r in out if r["marked"]],
        "assessed": [r for r in out if r["assessed"]],
        "residual": [r for r in out if r["residual"]],
        "action": [r for r in out if r["conclusion"] in ("preserve", "revise")],
    }
    assert len(groups["residual"]) == 497 and len(groups["action"]) == 149
    jobs = []
    for i, item in enumerate(logs):
        jobs.append(dict(id=item["id"], **{k: v[i] for k, v in measures.items()}))
    for name in ROUTES:
        assert len(measures[name]) == len(jobs)
        if name.startswith("catalog_") or name == "file_index":
            assert sum(measures[name]) == sum(r[name] for r in out)
    stats = dict(
        jobs={k: distribution(v) for k, v in measures.items()},
        groups={k: report(v) for k, v in groups.items()},
    )
    for g, group in groups.items():
        for surface in SURFACES:
            accepted = [r for r in group if r[surface]]
            stats["groups"][g][surface + "_depth"] = {
                k: distribution([x[k] for x in accepted if x[k] is not None])
                for k in ["path_depth", "catalog_depth"]
            }
    return stats, out, jobs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report_data, comparisons, summary = run()
    for name, body in [
        ("path-history-results.json", encode(report_data)),
        ("path-history-pairs.csv", csv_body(comparisons)),
        ("path-history-jobs.csv", csv_body(summary)),
    ]:
        emit(P / name, body, args.write)
    for name in ("all", "marked", "residual"):
        print(name, report_data["groups"][name]["coverage"])
    print(report_data["groups"]["residual"]["regional_depth"])
