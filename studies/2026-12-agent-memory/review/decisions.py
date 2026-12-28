"""Recreate choice program digests, calibrations and decision-to-task tables using stdlib."""

import argparse
import ast
import collections
import csv
import hashlib
import json
import re
import textwrap

from threads import P, check, compile_rows, read

SIDES = ["archive", "summary", "source", "earlier"]
VIEWS = {"correct": "trial", "focal": "check", "resolved": "resolved"}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def constant(filename, target):
    tree = ast.parse((P.parent / "paper_lab" / filename).read_text())
    return next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign) and n.targets[0].id == target
    )


def verify_pair(r, body):
    assert r["probe"] == digest(body)
    assert re.fullmatch("[0-9a-f]{64}", r["variant"])
    for i in (1, 2):
        receipt = dict(probe=r["probe"], variant=r["variant"], status=r[f"trial{i}"], trial=i)
        assert digest(json.dumps(receipt, ensure_ascii=False) + "\n") == r[f"digest{i}"]


def calibration():
    programs = constant("choices.py", "CHECKS")
    begin = constant("choice_checks.py", "START")
    end = constant("choice_checks.py", "END")
    refs = compile_rows("accepted", False)
    tasks = {r["number"]: r for r in refs if r["class_"] == "choice" and r["check"] == "required"}
    assert tasks.keys() == programs.keys() and len(tasks) == 24
    tasks[38] = refs[37]
    with (P.parent / "results/replay.csv").open() as f:
        rev = {r["id"]: r["opening_base"] for r in csv.DictReader(f)}
    raw = read("choices-reference")
    pairs = {(int(r["number"]), r["tree"]): r for r in raw}
    assert len(pairs) == len(raw) == 50
    text = {n: begin + textwrap.indent(prog, "    ") + end for n, prog in programs.items()}
    for n, task in tasks.items():
        for tree, state, status in [("base", "failed", False), ("accepted", "passed", True)]:
            r = pairs[n, tree]
            assert r["id"] == task["id"] and r["rev"] == rev[task["id"]]
            if n == 38:
                assert r["check"] == state + "/passed" and r["selector"].endswith(
                    "::test_random_includes_zero_excludes_one"
                )
                continue
            assert r["selector"] == task["selector"] and r["check"] == state
            assert r["trial1"] == r["trial2"] and (r["trial1"] == "pass") == status
            assert r["trial1"] not in ("unavailable", "timeout", "SyntaxError", "ImportError")
            if tree == "base":
                assert r["variant"] == digest("{}")
            verify_pair(r, text[n])
    print("24 choices distinguished by both executions, 1 additional paired regression control")
    return tasks, pairs, text


def results(tasks, pairs, text):
    rows = read("choices-study")
    answers = {(int(r["number"]), r["side"]): r for r in rows}
    assert len(answers) == len(rows) == 100
    evidence = {r["id"]: r for r in read("thread-judgments")}
    older = {r["id"]: r for r in read("strong-repairs") if r["arm"] == "archive"}
    triage = {(r["id"], r["arm"]): r for r in read("triage-repairs")}
    counts = collections.defaultdict(collections.Counter)
    cache = {}
    for n, task in tasks.items():
        group = answers[n, "archive"]
        key = task["id"]
        audit = evidence[key]
        for side in SIDES:
            row = answers[n, side]
            record = older[key] if side == "earlier" else triage[key, side]
            assert all(row[k] == pairs[n, "accepted"][k] for k in ("id", "rev", "selector"))
            assert all(row[k] == record[k] for k in ("resolved", "patch"))
            if n == 38:
                continue
            if record["patch"]:
                verify_pair(row, text[n])
                tup = (row["id"], record["patch"])
                assert cache.setdefault(tup, row["variant"]) == row["variant"]
            else:
                assert record["status"] == "parse" and not row["variant"]
                assert all(
                    row[f"{field}{i}"] == "parse" for field in ("check", "trial") for i in (1, 2)
                )
            p = int(row["trial1"] == row["trial2"] == "pass")
            q = int(row["check1"] == row["check2"] == "passed")
            z = int(row["resolved"])
            uncertain = int(
                row["trial1"] != row["trial2"]
                or row["trial1"]
                in {"timeout", "unavailable", "ImportError", "other", "RuntimeError"}
            )
            row.update(correct=p, focal=q, resolved=z, upper=p + uncertain)
            for label in [
                "all",
                "agreement/" + task["agreement"],
                "transfer/" + audit["note"],
                "proposal/" + str(int(bool(task["proposal"]))),
            ]:
                c = counts[label + "/" + side]
                c.update(
                    n=1,
                    correct=p,
                    focal=q,
                    resolved=z,
                    unclear=uncertain,
                    upper=p + uncertain,
                    choice_only=p * (1 - z),
                    task_only=z * (1 - p),
                    focal_only=q * (1 - p),
                    outside_focal=p * (1 - q),
                )
                c["status/" + row["trial1"]] += 1
        if n == 38:
            continue
        for a, b in [
            ("summary", "archive"),
            ("source", "archive"),
            ("summary", "source"),
            ("archive", "earlier"),
        ]:
            c = counts["compare/" + a + "-" + b]
            left, right = answers[n, a], answers[n, b]
            for k in VIEWS:
                c[k + "/gain"] += int(left[k] > right[k])
                c[k + "/loss"] += int(left[k] < right[k])
            c["lower_sum"] += left["correct"] - right["upper"]
            c["upper_sum"] += left["upper"] - right["correct"]
            c["n"] += 1
        assert group["id"] == key
    return dict(
        groups=counts,
        regression={
            s: [answers[38, s][k] for k in ("check1", "check2", "resolved")] for s in SIDES
        },
        disagreement={
            str(n): {s: [answers[n, s][k] for k in VIEWS] for s in SIDES}
            for n in sorted(text)
            if any(len({answers[n, s][k] for k in VIEWS}) > 1 for s in SIDES)
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--reference", action="store_true")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    inputs = calibration()
    if not args.reference:
        out = results(*inputs)
        check("choices-results.json", json.dumps(out, indent=2, sort_keys=True) + "\n", args.write)
        print({s: out["groups"]["all/" + s] for s in SIDES})
