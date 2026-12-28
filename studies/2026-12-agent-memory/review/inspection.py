"""Rebuild the path and field populations independently of the active tests."""

import argparse
import csv
import io
import math
from collections import Counter, defaultdict

if __package__:
    from .path_review import LABELS, P, contingent, digest, emit, encode, key, labels, read
    from .portfolios import in_order
else:
    from path_review import LABELS, P, contingent, digest, emit, encode, key, labels, read
    from portfolios import in_order

LIST = "inspection.jsonl"
LINKS = (
    "id",
    "earlier",
    "project",
    "number",
    "sha256",
    "issue",
    "pr",
    "earlier_issue",
    "earlier_pr",
)
CODING = ("assessment", "support", "evidence", "interpretation")
RANKS = ("bm25", "code", "combined")


def frame():
    options = {
        key(r): r
        for r in read(P / "path-history-pairs.csv")
        if any(r[mode] == "1" for mode in ("automatic", "regional", "file_index"))
    }
    field = {(r["id"], r["prior"]): r for r in read(P / "field-priors.csv")}
    universe = options.keys() | field.keys()
    assert (len(options), len(field), len(universe)) == (1924, 614, 2381)
    old = {}
    for name in ("content-review", "exposure-review", "path-review"):
        for row in read(P / f"{name}.csv"):
            k = key(row)
            if k not in universe:
                continue
            if k in old:
                assert row["assessment"] == old[k]["assessment"]
            else:
                old[k] = dict(row, census=name)
    assert len(old) == 1247
    groups = defaultdict(list)
    for r in read(P / "path-review.csv"):
        k = r["assessment"]
        if k in LABELS[:2]:
            k = "decision"
        groups[k].append(key(r))
    check = set()
    for k in ("decision", "pointer", "unrelated"):
        check.update(sorted(groups[k], key=lambda pair: digest("replicate", pair))[:32])
    assert len(check) == 96 and check <= old.keys()
    jobs = sorted((universe - old.keys()) | check, key=lambda pair: digest("final", pair))
    assert len(jobs) == 1230
    return options, field, old, check, jobs


def assessments():
    options, field, previous, check, jobs = frame()
    files = read(P / LIST)
    ratings = labels("inspection-ratings")
    assert len(files) == len(ratings) == len(jobs)
    citations = defaultdict(list)
    for r in read(P / "inspection-evidence.jsonl"):
        citations[r["number"]].append(r["ref"])
    control = []
    for i, (pair, meta, rating) in enumerate(zip(jobs, files, ratings), 1):
        assert key(meta) == pair and meta["number"] == i and rating[3].split() == citations[i]
        if pair in check:
            control.append((previous[pair]["assessment"], rating[1]))
        else:
            previous[pair] = dict(meta, **dict(zip(CODING, rating[1:])), census="inspection")
    assert set(previous) == (options.keys() | field.keys())
    return options, field, previous, contingent(control)


def report(rows):
    useful = [r for r in rows if r["assessment"] in LABELS[:2]]
    return dict(
        n=len(rows),
        jobs=len({r["id"] for r in rows}),
        labels=Counter(r["assessment"] for r in rows),
        decisions=len(useful),
        with_any=len({r["id"] for r in useful}),
        support=Counter(r["support"] for r in useful),
    )


def csv_text(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def compare(rows, mode, *, expected_jobs=496):
    """Match slots within jobs. Never borrow a record from another assignment."""
    by_job = defaultdict(list)
    for r in rows:
        if r["calendar"]:
            by_job[r["id"]].append(r)
    assert len(by_job) == expected_jobs
    ledger = []
    for job, items in sorted(by_job.items()):
        cap = sum(r[mode] for r in items)
        if not cap:
            continue
        pool = [r for r in items if r["file_index"]]
        output = {"observed": [r for r in items if r[mode]]}
        for method in (*RANKS, "path_depth"):
            output[method] = sorted(pool, key=lambda r: (r[method] or math.inf, r["earlier"]))[:cap]
        if mode == "regional":
            initial = [r for r in items if r["automatic"]]
            assert all(r["regional"] for r in initial)
            extra = [r for r in output["combined"] if not r["automatic"]]
            output["hybrid"] = initial + extra[: cap - len(initial)]
        for method, selection in output.items():
            assert len(set(map(key, selection))) == len(selection) <= cap
            if method in RANKS:
                assert len(selection) == min(len(pool), cap)
            if method == "hybrid":
                assert len(selection) == min(
                    len(pool) + sum(not r["file_index"] for r in initial), cap
                )
            ledger.append(measure(mode, job, items[0]["project"], method, selection, cap))
        ledger.append(measure(mode, job, items[0]["project"], "uniform", pool, cap))
    return ledger


def measure(mode, job, project, method, selection, cap):
    total = len(selection)
    n = min(cap, total)
    weight = n / total if total else 0
    actions = [r for r in selection if r["assessment"] in LABELS[:2]]

    def expected(count):
        return 1 - math.comb(total - count, n) / math.comb(total, n)

    plain = sum(r["support"] in ("request", "discussion") for r in actions)
    return dict(
        mode=mode,
        id=job,
        project=project,
        method=method,
        slots=cap,
        inspected=n,
        decisions=weight * len(actions),
        revisions=weight * sum(r["assessment"] == "revise" for r in actions),
        jobs=expected(len(actions)),
        plain=weight * plain,
        plain_jobs=expected(plain),
        uncertain=weight * sum(r["assessment"] == "uncertain" for r in selection),
    )


def comparison(ledger):
    group = defaultdict(list)
    actual = {r["id"]: r for r in ledger if r["method"] == "observed"}
    for row in ledger:
        group[row["method"]].append(row)
    out = {}
    for method, items in group.items():
        assert len(items) == len(actual)
        result = {
            k: math.fsum(r[k] for r in items)
            for k in (
                "slots",
                "inspected",
                "decisions",
                "jobs",
                "revisions",
                "plain",
                "plain_jobs",
                "uncertain",
            )
        }
        result["gained"] = in_order((1 - actual[r["id"]]["jobs"]) * r["jobs"] for r in items)
        result["lost"] = in_order(actual[r["id"]]["jobs"] * (1 - r["jobs"]) for r in items)
        assert math.isclose(
            result["gained"] - result["lost"],
            result["jobs"] - sum(r["jobs"] for r in actual.values()),
            abs_tol=1e-8,
        )
        out[method] = result
    omitted = {}
    for dropped in sorted({r["project"] for r in ledger}):
        omitted[dropped] = {
            measure: sum(
                r[measure] - actual[r["id"]][measure]
                for r in group["combined"]
                if r["project"] != dropped
            )
            for measure in ("decisions", "jobs", "plain", "plain_jobs")
        }
    return dict(jobs=len(actual), methods=out, omitted=omitted)


def build():
    options, field, source, control = assessments()
    rankings = {key(r): r for r in read(P / "inspection-ranks.csv")}
    assert set(rankings) == set(options)
    rows = []
    for pair, entry in sorted(source.items()):
        row = {col: entry[col] for col in (*LINKS, "census", *CODING)}
        obs = options.get(pair, {})
        row.update(field=int(pair in field), calendar=int(pair in options))
        for mark in ("automatic", "regional", "file_index", "path_depth"):
            row[mark] = int(obs.get(mark) or 0)
        for method in RANKS:
            row[method] = int(rankings.get(pair, {}).get(method, 0))
        rows.append(row)
    assert len(rows) == 2381
    summary = {
        marker: report([r for r in rows if r[marker]])
        for marker in ("calendar", "field", "automatic", "regional", "file_index")
    }
    summary["by_study"] = {
        study: report([r for r in rows if r["census"] == study])
        for study in sorted({r["census"] for r in rows})
    }
    summary["repeats"] = control
    ledger = []
    for route, n in (("automatic", 158), ("regional", 922)):
        part = compare(rows, route)
        summary[route + "_budget"] = comparison(part)
        assert (
            summary[route]["n"]
            == summary[route + "_budget"]["methods"]["observed"]["inspected"]
            == n
        )
        assert (
            summary[route]["decisions"]
            == summary[route + "_budget"]["methods"]["observed"]["decisions"]
        )
        ledger.extend(part)
    return rows, ledger, summary


def publish(write=False):
    rows, ledger, summary = build()
    emit(P / "inspection-pairs.csv", csv_text(rows), write)
    emit(P / "inspection-ledger.csv", csv_text(ledger), write)
    emit(P / "inspection-results.json", encode(summary), write)
    for field in ("field", "calendar", "automatic", "regional"):
        print(field, summary[field])
    print("Masked repeats", summary["repeats"]["all"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    publish(parser.parse_args().write)
