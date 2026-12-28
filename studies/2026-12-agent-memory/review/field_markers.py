"""Independent checks of paired receipts, marker coverage, costs and code interventions."""

import argparse
import math
import statistics
from collections import Counter

if __package__:
    from .verify import PAPER, cutoff, records, rows
else:
    from verify import PAPER, cutoff, records, rows

RATES = {
    "reference": (0.1, 5, 1.25),
    "fast_cache": (0.05, 5, 1.25),
    "flat_cache": (1, 5, 1),
    "raw": (1, 1, 1),
    "low_output": (0.1, 2, 1.25),
    "high_output": (0.1, 10, 1.25),
}
COLS = ("input", "write", "read", "output")


def key(r):
    return r["id"], r["arm"]


def verify_costs(pairs):
    for r in rows("field-costs"):
        a, b, c = RATES[r["scenario"]]
        adapted = {
            k: math.fsum(int(row[f]) * v for f, v in zip(COLS, (1, c, a, b)))
            for k, row in pairs.items()
        }
        diff = [
            cost - adapted[job, "reset"]
            for (job, arm), cost in adapted.items()
            if arm == "inherited"
        ]
        n = len(diff)
        assert n == 59
        mean = statistics.fmean(diff)
        d = cutoff(n, 0.05) * statistics.stdev(diff) / math.sqrt(n)
        for col, expected in (("lower", mean - d), ("upper", mean + d), ("mean", mean)):
            assert abs(float(r[col]) - expected) < 1e-6
        print(r["scenario"], round(mean), round(mean - d), round(mean + d))


def verify_swaps(pairs):
    jobs = {r["id"] for r in rows("field-chain-jobs") if int(r["delta"])}
    assert len(jobs) == 5
    reports = {key(r): r for r in rows("field-swaps")}
    trials = {key(r): r for r in records("field-swaps")}
    assert set(reports) == set(trials) == {k for k in pairs if k[0] in jobs}
    found = Counter()
    for k, r in reports.items():
        item = trials[k]
        orig = pairs[k]
        assert r["patch"] == item["patch"] == orig["patch"]
        assert r["grade"] == orig["resolved"]
        assert (
            int(r["unresolved"])
            == len(item["original"])
            == int(orig["failed_before"]) - int(orig["flipped"])
        )
        assert (int(r["unresolved"]) == 0) == bool(int(r["grade"]))
        if r["variant"]:
            assert len(item["trial_digests"]) == 2 and len(set(item["trial_digests"])) == 1
            assert r["trial_grade"] != r["grade"] and int(r["changed"]) == 1
            assert int(r["original_losses"]) == int(r["missing"]) == 0
            other = trials[k[0], "reset" if k[1] == "inherited" else "inherited"]
            assert item["trial"] == other["original"]
            assert int(r["trial_grade"]) == int(not item["trial"])
            found[k[0]] += 1
    assert Counter(found.values()) == {2: 2, 1: 3}
    print(
        len(jobs),
        "disagreements,",
        sum(found.values()),
        "interventions reproduced the other failure set",
    )


def verify_details(partial):
    for name, n in [("field", 2), ("local", 12), ("direct", 6), ("strong", 6), ("triage", 3)]:
        if partial and not (PAPER / (name + "-details.csv")).exists():
            continue
        reports = rows(name + "-details")
        groups = Counter()
        source = {
            (key(r), r["copy"]): r
            for r in rows(name + "-repairs")
            if r["id"] in {"s-knibbs__dataclasses-jsonschema-92", "mpmath__mpmath-847"}
        }
        assert n == len(reports) == len(source)
        done = {}
        for r in reports:
            ref = source.pop((key(r), r["copy"]))
            assert r["patch"] == ref["patch"] and r["resolved"] == ref["resolved"]
            if r["variant"]:
                assert r["check_1"] == r["check_2"] and len(r["check_1"]) == 64
                assert done.setdefault(r["variant"], r["check_1"]) == r["check_1"]
            else:
                assert r["status"] == ref["status"] == "parse"
            groups[
                (r["id"], r["status"], r.get("control"), r.get("conflict") or r.get("precision"))
            ] += 1
        print(name, n, len(done), dict(groups))


def run(partial):
    runs = {key(r): r for r in rows("field-repairs")}
    receipts = {key(r): r for r in records("field-operations")}
    assert len(runs) == 118 and len(receipts) == 113
    assert set(receipts) == {k for k, r in runs.items() if not r["reuse"]}
    records_by_pair = {(r["id"], r["earlier"]): r for r in rows("field-chain")}
    markers = rows("field-markers")
    assert len(markers) == 2 * len(records_by_pair) == 1228
    hits = Counter()
    denial = Counter()
    for k, row in receipts.items():
        ref = runs[k]
        tools = row["calls"]
        assert sum(n for c, n in tools.items() if not c.startswith(("clipped_", "failed_"))) == int(
            ref["tools"]
        )
        assert len(row["denied"]) == int(ref["denied"])
        assert sum(n for c, n in tools.items() if c.startswith("clipped_")) == int(ref["truncated"])
        assert sum(n for c, n in tools.items() if c.startswith("failed_")) == int(ref["failed"])
        for e in row["denied"]:
            denial[e["group"], e["compound"]] += 1
            for verb in e["cli"]:
                denial["m3m " + verb, e["compound"]] += 1
        hits.update(tools)
    print("Tools", dict(hits))
    print("Denials", dict(denial))
    for arm in ("reset", "inherited"):
        subset = [r for r in markers if r["arm"] == arm]
        assert {(r["id"], r["earlier"]) for r in subset} == set(records_by_pair)
        for r in subset:
            entry = records_by_pair[r["id"], r["earlier"]]
            assert r["precision"] == entry["precision"] and r["support"] == entry["support"]
            assert bool(int(r["first_m3m"])) == (
                arm == "inherited" and bool(int(entry["prior_full"]))
            )
            assert int(r["first_doc"]) == 0 or int(
                entry["archive" if arm == "inherited" else "archive_reset"]
            )
            if int(r["first_line"]):
                assert int(r["eligible_lines"]) and r["support"] == "code"
            if int(r["action_after"]):
                assert 0 < int(r["first_m3m"]) < int(r["action_after"])
        for group in ("all", "decision", "states"):
            group_rows = [
                r
                for r in subset
                if group == "all"
                or (group == "decision" and r["precision"])
                or r["precision"] == group
            ]
            print(
                arm,
                group,
                len(group_rows),
                {col: sum(bool(int(r[col])) for r in group_rows) for col in list(markers[0])[5:]},
            )
    verify_costs(runs)
    verify_swaps(runs)
    verify_details(partial)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--partial", action="store_true")
    run(p.parse_args().partial)
