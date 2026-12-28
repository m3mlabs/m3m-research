"""Reproduce the post hoc diagnosis of P+ disagreements from study records."""

import argparse
import collections
import csv
import io
import json

from verify import PAPER, records, rows

COMPARISONS = [("summary", "archive"), ("summary", "source"), ("source", "archive")]


def input_rows():
    patches = rows("strong-repairs")
    responses = {(r["id"], r["arm"]): r for r in patches}
    assert len(responses) == len(patches) == 501
    prior = {r["id"]: r for r in rows("opportunity")}
    ordered = sorted(rows("note-review"), key=lambda r: int(r["num"]))
    jobs = [
        r["id"]
        for r in ordered
        if len({responses[r["id"], a]["resolved"] for a in ["archive", "summary", "source"]}) > 1
    ]
    judgments = [
        line.split("\t") for line in (PAPER / "patch-reasons.tsv").read_text().splitlines()
    ]
    assert len(jobs) == len(judgments) == 21
    all_pairs = []
    failures = set()
    for i, (k, label) in enumerate(zip(jobs, judgments), 1):
        n, pr, category, reason = label
        assert int(n) == i and k.endswith("-" + pr) and len(reason) > 60
        assert category in {"Shared", "Separate", "Different", "None", "Open", "Format"}
        r = prior[k]
        for a, b in COMPARISONS:
            left, right = responses[k, a], responses[k, b]
            diff = int(left["resolved"]) - int(right["resolved"])
            if not diff:
                continue
            loser = right if diff > 0 else left
            failures.add((k, loser["patch"]))
            assert (category == "Format") == (loser["status"] == "parse")
            if category != "Format":
                assert (category == "None") == (r["point"] == "none")
            all_pairs.append(
                dict(
                    number=i,
                    id=k,
                    comparison=a + "_" + b,
                    delta=diff,
                    failed=loser["arm"],
                    failure=loser["status"],
                    first=left["patch"],
                    second=right["patch"],
                    first_response=left["response"],
                    second_response=right["response"],
                    point=r["point"],
                    transfer=r["transfer"],
                    conveys=r["conveys"] if a == "summary" else "",
                    constraint=r["reason"],
                    relation=category,
                    diagnosis=reason,
                )
            )
    assert len(all_pairs) == 42 and len(failures) == 23
    return all_pairs, failures, responses


def results(failures, responses, stage="patch"):
    count = 27 if stage == "patch" else 5
    schedule = records(stage + "-trials")
    observed = rows(stage + "-tests")
    assert len(observed) == 2 * count and len(schedule) == count
    assert {(r["id"], r["patch"]) for r in schedule} == failures
    assert len({(r["id"], r["variant"]) for r in schedule}) == count
    winners = {(r["id"], r["patch"]) for r in responses.values() if r["resolved"] == "1"}
    attempts = []
    for n, r in enumerate(schedule):
        orig = responses[r["id"], r["arm"]]
        assert r["patch"] == orig["patch"] and r["response"] == orig["response"]
        pair = observed[2 * n : 2 * n + 2]
        for t, test in enumerate(pair, 1):
            assert int(test["trial"]) == t and all(str(val) == test[key] for key, val in r.items())
            assert test["resolved"] == str(int(test["status"] == "reproduced"))
            assert len(test["test_hash"]) == 64
            if int(test["resolved"]):
                assert int(test["total"]) and int(test["missing"]) == int(test["lost"]) == 0
        attempts.append(
            dict(
                **r,
                same_winner=(r["id"], r["variant"]) in winners,
                passed=all(int(x["resolved"]) for x in pair),
                stable=pair[0]["test_hash"] == pair[1]["test_hash"],
                repeat=pair[0]["resolved"] == pair[1]["resolved"],
            )
        )
    if stage == "patch":
        assert sum(x["same_winner"] for x in attempts) == 3
    return attempts


def counts(pairs, attempts):
    report = {}
    for a, b in COMPARISONS:
        key = a + "_" + b
        section = [r for r in pairs if r["comparison"] == key]
        report[key] = dict(
            count=len(section),
            gain=sum(r["delta"] > 0 for r in section),
            harm=sum(r["delta"] < 0 for r in section),
            relations=dict(collections.Counter(r["relation"] for r in section)),
        )
    for status, arr in [
        ("all", attempts),
        ("novel", [r for r in attempts if not r["same_winner"]]),
    ]:
        report[status] = dict(
            total=len(arr),
            passed=sum(r["passed"] for r in arr),
            distinct_failures=len({(r["id"], r["patch"]) for r in arr if r["passed"]}),
            tasks_recovered=len({r["id"] for r in arr if r["passed"]}),
            matching_grade=sum(r["repeat"] for r in arr),
            identical_test_record=sum(r["stable"] for r in arr),
            unresolved=[r["variation"] for r in arr if not r["passed"]],
        )
    return report


def save(name, value, write):
    path = PAPER / name
    if write and not path.exists():
        path.write_text(value)
    assert path.read_text() == value


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--input", action="store_true")
    args = ap.parse_args()
    pairs, failures, responses = input_rows()
    print(len(pairs), "pairings from 21 tasks.", len(failures), "distinct failures.")
    if not args.input:
        attempts = results(failures, responses)
        report = counts(pairs, attempts)
        print(report)
        later = failures - {(r["id"], r["patch"]) for r in attempts if r["passed"]}
        assert len(later) == 3
        extra = results(later, responses, "interaction")
        print("Follow-up", [(x["variation"], x["passed"], x["stable"]) for x in extra])
        buf = io.StringIO()
        wr = csv.DictWriter(buf, fieldnames=list(pairs[0]), lineterminator="\n")
        wr.writeheader()
        wr.writerows(pairs)
        save("patch-pairs.csv", buf.getvalue(), args.write)
        save("patch-results.json", json.dumps(report, indent=2, sort_keys=True) + "\n", args.write)
