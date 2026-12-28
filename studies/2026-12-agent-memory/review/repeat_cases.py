"""Tie every repeat contrast to its tests, earlier judgment and specific edit reading."""

import argparse
import csv
from collections import Counter, defaultdict

from inspection import csv_text
from replication import check, compile_pairs
from test_evidence import control, label, symbols
from verify import PAPER, records, rows


def judgments():
    with (PAPER / "repeat-reasons.tsv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def check_trials(out):
    # Cross-check names, membership and changes without trusting any aggregate count.
    controls = {(r["id"], int(r["attempt"])): r for r in rows("public-controls")}
    by = defaultdict(list)
    for r in out:
        by[r["id"]].append(r)
    for case in records("test-evidence"):
        k = case["id"]
        if k not in by:
            continue
        n = len(case["names"])
        before = symbols(control(case, controls), n)
        tests = {(r["patch"], r["first"], r["second"]): r for r in case["submissions"]}
        for record in by.pop(k):
            r = record["loser"]
            sub = tests[r["patch"], r["first_hash"], r["repeat_hash"]]
            for t, post in zip(record["tests"], sub["trials"]):
                if t.get("error"):
                    assert t["error"] == post["error"]
                    continue
                after = symbols(post, n)
                failed = {name for name, y in zip(case["names"], after) if y == "f"}
                lost = {
                    name
                    for name, x, y in zip(case["names"], before, after)
                    if x == "p" and y != "p"
                }
                assert failed == {label(k, name) for name in t["failed"]}
                assert lost == {label(k, name) for name in t["lost"]}
    assert not by
    print("Individual test outcomes matched the test archive.")


def link():
    fresh = rows("replication-repairs")
    repairs = {(r["id"], int(r["copy"]), r["arm"]): r for r in fresh}
    history = {r["id"]: r for r in rows("opportunity")}
    before = {(r["id"], r["patch"]) for r in rows("strong-repairs")}
    jobs = defaultdict(dict)
    for r in compile_pairs(fresh):
        if r["delta"]:
            jobs[r["id"]][r["copy"]] = r
    trials = records("repeat-failures")
    tests = {(r["id"], r["round"] - 1): r for r in trials}
    assert len(jobs) == 19 and len(tests) == len(trials) == 33
    cases = judgments()
    assert len(cases) == len(jobs)
    report, failed = [], []
    for j, (k, x) in enumerate(zip(sorted(jobs), cases), 1):
        assert int(x["case"]) == j and k.endswith("-" + x["pr"])
        marks = "".join(
            {-1: "B", 0: ".", 1: "N"}[jobs[k].get(i, {}).get("delta", 0)] for i in range(3)
        )
        assert x["winner"] == marks, k
        recurring = max(marks.count(c) for c in "BN") >= 2
        assert x["choice"] in ({"same", "varied"} if recurring else {"na"})
        h = history[k]
        assert x["relation"] in {"Different", "Shared", "Open", "None", "Separate", "Format"}
        assert (h["point"] == "none") == (x["relation"] == "None")
        assert len(x["assessment"]) > 66 and x["assessment"].endswith(".")
        for i, d in sorted(jobs[k].items()):
            harm = d["delta"] < 0
            a, b = (repairs[k, i, arm] for arm in ("archive", "summary"))
            loser, winner = (b, a) if harm else (a, b)
            t = tests.pop((k, i))
            assert loser["resolved"] == "0" and winner["resolved"] == "1"
            assert loser["arm"] == t["arm"] and len(t["tests"]) == 2
            for run in t["tests"]:
                if run.get("error"):
                    assert run["error"] == loser["error"]
                else:
                    for key in ("lost", "failed"):
                        assert run[key] == sorted(set(run[key]))
                        assert all("::" in name and name.isascii() for name in run[key])
            if "lost" in t["tests"][0]:
                assert len(t["tests"][0]["lost"]) == int(loser["lost"])
            failed.append(dict(**t, loser=loser))
            report.append(
                dict(
                    id=k,
                    case=j,
                    round=i + 1,
                    delta=d["delta"],
                    initial=d["discovery"],
                    archive=a["patch"],
                    summary=b["patch"],
                    prior_archive=int((k, a["patch"]) in before),
                    prior_summary=int((k, b["patch"]) in before),
                    failure=loser["status"],
                    error=loser["error"],
                    checks_changed=int(t["tests"][0] != t["tests"][1]),
                    support=h["support"],
                    point=h["point"],
                    conveys=h["conveys"],
                    earlier=h["reason"],
                    **{col: x[col] for col in ("winner", "relation", "choice", "assessment")},
                )
            )
    assert not tests
    return report, failed


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--evidence", action="store_true")
    args = p.parse_args()
    out, logs = link()
    if args.evidence:
        check_trials(logs)
    check("repeat-cases.csv", csv_text(out), args.write)
    print("Pairs by relation and gain", Counter((r["relation"], r["delta"]) for r in out))
    print("Same side, same choice", Counter(x["choice"] for x in judgments()))
    print("Pairs with different failures", sum(r["checks_changed"] for r in out))
