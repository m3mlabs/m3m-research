"""Regrade each accepted control and two executions of every evaluated public submission."""

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

from threads import check
from verify import records, rows

PANELS = ("local", "direct", "strong", "triage", "field", "replication", "ticket")
STATUS = {
    c: t
    for c, t in zip(
        "pfsxu-", ["passed", "failed", "skipped", "expected", "unavailable", "unobserved"]
    )
}
SHA = re.compile(r"[0-9a-f]{64}")


def label(key, name):
    return hashlib.sha256((key + "\0" + name).encode()).hexdigest()


def symbols(attempt, n):
    if attempt.get("error"):
        assert "states" not in attempt
        return "-" * n
    text = attempt["states"]
    assert len(text) == n and set(text) <= STATUS.keys()
    return text


def assess(roles, pre, post):
    # No report order or outcome labels from the collector enter this calculation.
    n = len(roles)
    left = symbols(pre, n)
    right = symbols(post, n)
    if pre.get("error") or post.get("error"):
        return dict(status="runtime", resolved=0, error=post.get("error", ""))
    pairs = collections.Counter(zip(roles, left, right))
    flips = pairs["T", "f", "p"]
    stayed = pairs["R", "p", "p"]
    targets = roles.count("T")
    guards = roles.count("R")
    assert targets and guards
    lost = sum(k for (_, x, y), k in pairs.items() if x == "p" and y != "p")
    missing = sum(k for (role, x, y), k in pairs.items() if role != "-" and "-" in (x, y))
    if missing:
        status = "missing_selector"
    elif flips != targets:
        status = "no_exact_flip"
    elif stayed != guards or lost or post["exit"] != 0:
        status = "regression_or_other_failure"
    else:
        status = "reproduced"
    return dict(
        status=status,
        resolved=int(status == "reproduced"),
        error="",
        failed_before=sum(k for (role, x, _), k in pairs.items() if role == "T" and x == "f"),
        required=targets,
        regressions=guards,
        flipped=flips,
        stayed=stayed,
        lost=lost,
        missing=missing,
    )


def control(case, book):
    k = case["id"]
    names = case["names"]
    roles = case["roles"]
    assert names == sorted(set(names)) and all(SHA.fullmatch(h) for h in names)
    assert len(names) == len(roles) and set(roles) <= {"T", "R", "-"}
    valid = None
    for i, rec in enumerate(case["calibration"]):
        assert i == rec["attempt"]
        ref = book.pop((k, i))
        assert rec["checksum"] == ref["checksum"]
        fresh = assess(roles, rec["before"], rec["after"])
        assert fresh["status"] == ref["status"]
        if fresh["resolved"] and valid is None:
            valid = rec["before"]
    assert valid is not None
    return valid


def verify_grade(r, pair, trial):
    v1, v2 = pair
    for key in (
        "status",
        "resolved",
        "error",
        "failed_before",
        "flipped",
        "stayed",
        "lost",
        "missing",
        "required",
        "regressions",
    ):
        if key in r:
            assert str(v1.get(key, "")) == r[key], (r["id"], r["arm"], key, v1.get(key), r[key])
    assert r["repeated" if "repeated" in r else "repeat"] == v2["status"]
    assert int(r["second"]) == v2["resolved"]
    assert int(r["double"]) == v1["resolved"] * v2["resolved"]
    disagree = int(v1["resolved"] != v2["resolved"])
    assert int(r["disagree"]) == disagree
    ambiguity = any(
        grade["status"] in ("runtime", "missing_selector")
        and grade["error"] not in ("SyntaxError", "IndentationError")
        for grade in (pair if "test1" in r else pair[:1])
    )
    assert bool(int(r["unclear"])) == (ambiguity or bool(disagree))
    if r.get("total_after"):
        assert int(r["total_after"]) == sum(s != "-" for s in trial.get("states", ""))


def validate(cases, panels):
    ctl = {(r["id"], int(r["attempt"])): r for r in rows("public-controls")}
    meta = {r["id"]: r for r in records("after-frame")}
    selector = {
        r["id"]: r["selector"]
        for r in rows("choices-reference")
        if r["tree"] == "accepted" and r["probe"]
    }
    assert len(meta) == len(cases) == 167 and set(meta) == {r["id"] for r in cases}
    index, summary = {}, collections.Counter()
    changes = []
    for case in cases:
        k = case["id"]
        assert case["base"] == meta[k]["base"] and case["interpreter"] == meta[k]["environment"][1]
        control_run = control(case, ctl)
        mask = case["roles"]
        summary.update(
            jobs=1,
            targets=mask.count("T"),
            guards=mask.count("R"),
            ids=len(mask),
            calibration=len(case["calibration"]),
        )
        focal = case["names"].index(label(k, selector[k])) if k in selector else None
        if focal is not None:
            assert mask[focal] == "T"
        for obs in case["submissions"]:
            key = (k, obs["patch"], obs["first"], obs["second"])
            assert key not in index and all(SHA.fullmatch(x) for x in key[1:])
            assert len(obs["trials"]) == 2
            pair = [assess(mask, control_run, trial) for trial in obs["trials"]]
            detail = (
                [STATUS[symbols(t, len(mask))[focal]] for t in obs["trials"]]
                if focal is not None
                else None
            )
            index[key] = (pair, detail, obs["trials"][0])
            if obs["trials"][0] != obs["trials"][1]:
                left, right = [symbols(v, len(mask)) for v in obs["trials"]]
                changed = [
                    dict(name=case["names"][i], role=mask[i], one=STATUS[x], two=STATUS[y])
                    for i, (x, y) in enumerate(zip(left, right))
                    if x != y
                ]
                changes.append(
                    dict(
                        id=k,
                        patch=key[1],
                        first=key[2],
                        second=key[3],
                        grades=pair,
                        changed=changed,
                    )
                )
            summary.update(
                submissions=1,
                passing_first=pair[0]["resolved"],
                grade_change=int(pair[0]["resolved"] != pair[1]["resolved"]),
                state_change=int(obs["trials"][0] != obs["trials"][1]),
            )
    assert not ctl
    seen = set()
    reports = {}
    for panel in panels:
        count = collections.Counter()
        for r in rows(panel + "-repairs"):
            count["n"] += 1
            if not r["patch"]:
                assert r["status"] in ("invalid", "empty", "parse") and not int(r["resolved"])
                count["unsubmitted"] += 1
                continue
            pair_key = (
                (r["test1"], r["test2"])
                if panel in ("ticket", "unmarked")
                else (r["first_hash"], r["repeat_hash"])
            )
            key = (r["id"], r["patch"], *pair_key)
            grades, detail, trial = index[key]
            verify_grade(r, grades, trial)
            if panel in ("ticket", "unmarked") and detail:
                assert [r["target1"], r["target2"]] == detail
                count["focus_checked"] += 1
            count.update(passed=grades[0]["resolved"], checked=1, new_evidence=int(key not in seen))
            seen.add(key)
        reports[panel] = count
    assert index.keys() == seen
    return dict(total=summary, panels=reports, differences=changes)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--pilot", type=Path)
    a = p.parse_args()
    if a.pilot:
        assert not a.write
        cases = [json.loads(x) for x in a.pilot.read_text().splitlines()]
        report = validate(cases, PANELS[:5])
    else:
        report = validate(records("test-evidence"), PANELS)
        check("test-coverage.json", json.dumps(report, indent=2, sort_keys=True) + "\n", a.write)
    print(dict(report["total"]))
    for k, v in report["panels"].items():
        print(k, dict(v))


if __name__ == "__main__":
    main()
