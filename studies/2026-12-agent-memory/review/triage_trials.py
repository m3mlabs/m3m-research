"""Join the frozen J variation list to original edits, test summaries and probe receipts."""

import argparse
import json
import re
from collections import defaultdict

from decisions import calibration, verify_pair
from threads import check, read, rows


def expected():
    changed = {int(r["number"]) for r in read("thread-splits") if r["relation"] == "Different"}
    targets = {
        12: ("reject", "accept", "accept"),
        41: ("keyword", "positional", "positional"),
        65: ("", "zero", "type"),
        67: ("recursive", "unchanged", "unchanged"),
        74: ("discard", "retain", "retain"),
        86: ("keyword_only", "renamed", "renamed"),
    }
    assert changed == set(targets)
    cases = {
        (i, arm, name)
        for i, t in targets.items()
        for arm, name in zip(("archive", "summary", "source"), t)
        if name
    }
    cases.update(
        (72, side, var) for side in ("summary", "source") for var in ("inner", "fuzz", "both")
    )
    partial = {
        (int(r["number"]), r["side"], "inspect")
        for r in read("choices-study")
        if r["trial1"] == "pass" and r["resolved"] == "0"
    }
    assert len(cases) == 23 and len(partial) == 6
    return cases | partial


def assess():
    _, _, programs = calibration()
    tasks = {int(r["number"]): r for r in read("thread-effects")}
    submissions = {(r["id"], r["arm"]): r for r in read("triage-repairs")}
    submissions.update(
        {(r["id"], "earlier"): r for r in read("strong-repairs") if r["arm"] == "archive"}
    )
    orig = {(int(r["number"]), r["side"]): r for r in read("choices-study")}
    plan, actual = rows("triage-trials"), rows("triage-tests")
    previous = {(r["id"], r["variant"], int(r["trial"])): r for r in read("patch-tests")}
    assert len(plan) == len(actual) == 29
    assert expected() == {(p["number"], p["side"], p["variation"]) for p in plan}
    inspected = {}
    sets = defaultdict(list)
    for index, (p, r) in enumerate(zip(plan, actual), 1):
        assert r["index"] == index and all(r[k] == v for k, v in p.items())
        n, arm, v, key = p["number"], p["side"], p["variation"], p["id"]
        s = submissions[key, arm]
        assert (key, p["selector"]) == (tasks[n]["id"], tasks[n]["selector"])
        assert s["response"] == p["response"] and s["patch"] == p["patch"]
        assert int(s["resolved"]) == p["original"]
        assert (v == "inspect") == (s["patch"] == p["variant"]) == (s["response"] == p["text_hash"])
        assert all(
            re.fullmatch(r"[0-9a-f]{64}", p[k])
            for k in ("patch", "variant", "response", "text_hash")
        )
        focus = r["focus"]
        if n == 65:
            assert not focus and not p["selector"]
            opposite = submissions[key, "source" if arm == "summary" else "summary"]
            assert p["variant"] == opposite["patch"]
        else:
            verify_pair(focus, programs[n])
            if v == "inspect":
                assert all(orig[n, arm][k] == value for k, value in focus.items())
        trials = r["tests"]
        assert len(trials) == (1 if v == "inspect" else 2)
        for i, t in enumerate(trials, 1):
            assert re.fullmatch(r"[0-9a-f]{64}", t["test_hash"])
            assert t["resolved"] == int(t["status"] == "reproduced")
            assert not (t["resolved"] and (t["error"] or t["lost"] or t["missing"] or t["failed"]))
            assert set(t["sites"]) <= set(t["failed"])
            assert not (t["matches"] and t["changed"])
            assert [k for k, x, y in t["changed"] if x != y] == sorted(
                {k for k, x, y in t["changed"]}
            )
            known = previous.get((key, p["variant"], i))
            assert bool(known) == bool(p["prior"])
            if known:
                assert t["test_hash"] == known["test_hash"]
            if n != 65 and not t["error"]:
                before = orig[n, arm]["check1"]
                for k, x, y in t["changed"]:
                    if k == p["selector"]:
                        assert x == before
                        before = y
                assert before == t["check"]
        if v == "inspect":
            assert inspected.setdefault((key, p["patch"]), trials) == trials
            kind = "inspect"
        else:
            kind = {65: "type", 72: "handle"}.get(n, "add" if arm == "archive" else "remove")
        sets[kind].append(
            dict(
                n=n,
                side=arm,
                edit=v,
                old=p["original"],
                original_test=(orig[n, arm]["trial1"] if n != 65 else None),
                test=focus.get("trial1"),
                check=trials[0]["check"],
                result=trials[0]["resolved"],
                matches=trials[0]["matches"],
                other=sum(k != p["selector"] for k, x, y in trials[0]["changed"]),
                stable=int(trials[-1] == trials[0] and focus.get("trial1") == focus.get("trial2")),
            )
        )
    assert len(inspected) == 5 and sum(p["prior"] for p in plan) == 1
    return dict(sets)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    out = assess()
    check("triage-trial-results.json", json.dumps(out, indent=2, sort_keys=True) + "\n", a.write)
    for k, values in out.items():
        print(
            k,
            len(values),
            "stable",
            sum(r["stable"] for r in values),
            "original",
            sum(r["old"] for r in values),
            "after",
            sum(r["result"] for r in values),
        )
