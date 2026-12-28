"""Read both the Git and memory results at locations chosen using the issue alone."""

import argparse
import re
from collections import Counter, defaultdict

if __package__:
    from .inspection import CODING, LINKS, RANKS, compare, comparison, csv_text, measure, report
    from .issue_census import histories
    from .path_review import LABELS, P, contingent, digest, emit, encode, key, labels, read
else:
    from inspection import CODING, LINKS, RANKS, compare, comparison, csv_text, measure, report
    from issue_census import histories
    from path_review import LABELS, P, contingent, digest, emit, encode, key, labels, read

FOLDER = "control-ratings"
LIST = "file-control.jsonl"
POOLS = ("automatic", "regional", "whole_file", "file_index", "log")


def frame():
    positions, _ = histories()
    queries = {key(r): r for r in read(P / "issue-pairs.csv") if r["method"] == "issue"}
    assert positions.keys() == queries.keys()
    options = {}
    for pair, row in queries.items():
        pos = positions[pair]
        a, b, c = [int(row[f]) for f in ("read", "lookup", "full")]
        assert a <= b <= c
        if c or pos["depth"] or pos["on_path"]:
            options[pair] = dict(
                history=int(row["history"]),
                automatic=a,
                regional=b,
                whole_file=c,
                file_index=pos["on_path"],
                path_depth=pos["depth"] or 0,
                log=int(bool(pos["depth"])),
                calendar=1,
            )
    assert len(options) == 2522
    assert [sum(r[k] for r in options.values()) for k in POOLS] == [113, 912, 2062, 1976, 2437]
    old = {}
    for name, count in zip(
        ("inspection-pairs", "content-review", "issue-census", "exposure-review"),
        (1134, 1150, 1552, 1554),
    ):
        for entry in read(P / (name + ".csv")):
            k = key(entry)
            if k not in options:
                continue
            prior = old.setdefault(k, dict(entry, retained=name))
            assert all(entry[f] == prior[f] for f in ("assessment", "support"))
        assert len(old) == count
    groups = defaultdict(list)
    for k, x in old.items():
        g = x["assessment"]
        groups["decision" if g in LABELS[:2] else g].append(k)
    checks = set()
    for group in ("decision", "pointer", "unrelated"):
        checks.update(sorted(groups[group], key=lambda k: digest("control-check", k))[:32])
    new = options.keys() - old.keys()
    assert sum(not options[k]["history"] for k in new) == 537
    jobs = sorted(checks | new, key=lambda k: digest("control-mix", k))
    assert len(checks) == 96 and len(jobs) == 1064
    return options, old, checks, jobs


def assemble():
    options, retained, checks, jobs = frame()
    ranking = read(P / "control-ranks.csv")
    assert [key(r) for r in ranking] == sorted(options)
    ranks = {key(r): {s: int(r[s]) for s in RANKS} for r in ranking}
    for row in read(P / "inspection-ranks.csv"):
        k = key(row)
        if k in ranks:
            assert all(ranks[k][s] == int(row[s]) for s in RANKS)
    receipts = defaultdict(list)
    for row in read(P / "control-evidence.jsonl"):
        assert re.fullmatch("[a-f0-9]{64}", row["sha256"])
        receipts[row["number"]].append(row["ref"])
    files = read(P / LIST)
    ratings = labels(FOLDER)
    assert len(files) == len(jobs) == len(ratings) == len(receipts)
    pairs = []
    for n, (k, r, entry) in enumerate(zip(jobs, files, ratings), 1):
        assert key(r) == k and r["number"] == n and r["source"] == "trace"
        assert re.fullmatch("[a-f0-9]{64}", r["sha256"])
        assert entry[3].split() == receipts[n]
        if k in checks:
            pairs.append((retained[k]["assessment"], entry[1]))
        else:
            assert k not in retained
            retained[k] = dict(r, **dict(zip(CODING, entry[1:])), retained="file-control")
    assert len(pairs) == 96 and retained.keys() == options.keys()
    rows = []
    for k, flags in sorted(options.items()):
        r = retained[k]
        row = {name: r[name] for name in (*LINKS, *CODING, "retained")}
        row.update(flags, **ranks[k])
        assert all(row[c] > 0 for c in RANKS)
        rows.append(row)
    return rows, contingent(pairs)


def top(items, pool, rank, cap):
    return sorted([v for v in items if v[pool]], key=lambda r: (r[rank], r["earlier"]))[:cap]


def contrast(part, projects):
    """Also check the job difference for each comparator across all 51 omissions."""
    result = comparison(part)
    grouped = defaultdict(Counter)
    for r in part:
        grouped[r["method"]][r["project"]] += r["jobs"]
    base = result["methods"]["observed"]["jobs"]
    projects = sorted(set(projects.values()))
    assert len(projects) == 51
    omitted = {}
    for method, values in grouped.items():
        if method == "observed":
            continue
        difference = result["methods"][method]["jobs"] - base
        omitted[method] = {
            p: round(difference - (values[p] - grouped["observed"][p]), 9) for p in projects
        }
    for p, old in result["omitted"].items():
        assert old["jobs"] == omitted["combined"][p]
    result["omitted_jobs"] = omitted
    return result


def increment(rows):
    """Distinguish another related release from the first lead to any decision."""
    useful = [r for r in rows if r["assessment"] in LABELS[:2]]
    base = {r["id"] for r in useful if r["history"]}
    more = {}
    for mode in POOLS:
        tips = [r for r in useful if r[mode] and not r["history"]]
        jobs = {r["id"] for r in tips}
        more[mode] = {
            "pairs": len(tips),
            "jobs": len(jobs),
            "first": len(jobs - base),
            "projects": len({r["project"] for r in tips}),
        }
    return dict(prior=len(base), extra=more)


def evaluate(rows, projects, jobs):
    by_job = defaultdict(list)
    for r in rows:
        assert r["project"] == projects[r["id"]]
        by_job[r["id"]].append(r)
    assert len(projects) == 952 and len(by_job) == jobs
    stats = {name: report([r for r in rows if r[name]]) for name in POOLS}
    stats["union"] = report(rows)
    stats["new"] = report([r for r in rows if r["retained"] == "file-control"])
    for x, y in (
        ("log", "regional"),
        ("log", "whole_file"),
        ("file_index", "regional"),
        ("log", "file_index"),
    ):
        for a, b in ((x, y), (y, x)):
            stats[a + "_only_vs_" + b] = report([r for r in rows if r[a] and not r[b]])
    ledger = []
    for mode in ("automatic", "regional"):
        part = compare(rows, mode, expected_jobs=jobs)
        for job, items in sorted(by_job.items()):
            n = sum(r[mode] for r in items)
            if not n:
                continue
            for rank in ("path_depth", "combined"):
                chosen = top(items, "log", rank, n)
                part.append(measure(mode, job, projects[job], "log_" + rank, chosen, n))
        comp = contrast(part, projects)
        assert comp["methods"]["observed"]["decisions"] == stats[mode]["decisions"]
        assert comp["methods"]["observed"]["jobs"] == stats[mode]["with_any"]
        stats[mode + "_budget"] = comp
        ledger.extend(part)
    for n in (1, 3):
        mode = "cap" + str(n)
        part = []
        for job, proj in sorted(projects.items()):
            for pool in POOLS:
                chosen = top(by_job.get(job, []), pool, "combined", n)
                name = {"regional": "observed", "file_index": "combined"}.get(pool, pool)
                part.append(measure(mode, job, proj, name, chosen, n))
        stats[mode] = contrast(part, projects)
        ledger.extend(part)
    return stats, ledger


def build():
    rows, repeat = assemble()
    projects = {q["id"]: p["project"] for p in read(P / "issue-routes.jsonl") for q in p["readers"]}
    extra = [r for r in rows if not r["history"]]
    assert len(rows) == 2522 and len(extra) == 1390
    stats = dict(repeats=repeat, sources=Counter(r["retained"] for r in rows))
    ledger = []
    for scope, items, jobs in (("all", rows, 586), ("additional", extra, 355)):
        stats[scope], part = evaluate(items, projects, jobs)
        ledger.extend(dict(scope=scope, **r) for r in part)
    assert stats["all"]["regional"]["decisions"] == 170
    assert stats["additional"]["regional"]["decisions"] == 55
    extra = {"increment": increment(rows)}
    for mode, counts in extra["increment"]["extra"].items():
        assert stats["additional"][mode]["with_any"] == counts["jobs"]
        assert stats["additional"][mode]["decisions"] == counts["pairs"]
    for scope in ("all", "additional"):
        extra[scope] = {
            name: r.pop("omitted_jobs") for name, r in stats[scope].items() if "omitted_jobs" in r
        }
    return rows, ledger, stats, extra


def publish(write=False):
    rows, ledger, stats, extra = build()
    emit(P / "control-pairs.csv", csv_text(rows), write)
    emit(P / "control-ledger.csv", csv_text(ledger), write)
    emit(P / "control-results.json", encode(stats), write)
    emit(P / "control-coverage.json", encode(extra), write)
    for scope in ("all", "additional"):
        print(scope, stats[scope]["union"])
    print("Repeat judgments", stats["repeats"]["action"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    publish(p.parse_args().write)
