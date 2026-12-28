"""Verify interface diagnostics and original regression checks against the frozen follow-up."""

import argparse
import csv
import io
import json
import textwrap
from collections import Counter, defaultdict

from after import division
from after_frame import EMPTY, OBSERVED, SHA, calibration, index, inputs, schedule
from decisions import constant, digest
from threads import check
from verify import records, rows

# The selector runner is survival.EXACT used for the earlier test history.
RUNNER = "db93a0188eaa30c21386a636ec0abaa9aacc3521f56bf705d033a4d4d9951cf9"


def stable(states):
    assert len(states) == 2
    return states[0] if states[0] == states[1] else "disagree"


def uncollected():
    original = {
        (r["id"], r["number"]): r
        for r in records("after-selector-controls")
        if all(t.get("exit") == 5 for t in r["runs"])
    }
    findings = Counter()
    for r in records("after-collection"):
        old = original.pop((r["id"], r["number"]))
        assert old["variant"] == r["variant"] and old["program"] == RUNNER == r["original"]
        assert r["diagnostic"] == "bb2fbed201f45bf057bd822fec0012e04589f90795c65b2c49a8220610179254"
        assert old["runs"] == [{k: v for k, v in t.items() if k != "observed"} for t in r["runs"]]
        assert r["runs"][0] == r["runs"][1]
        ex = r["runs"][0]["observed"]
        if r["number"] == 56:
            assert not ex["issues"] and ex["total"] == 16
            assert old["selector"].endswith("[False-None]")
            assert old["selector"].replace("[False-None]", "[False-1]") in ex["other"]
            findings["changed_parameter"] += 1
        else:
            assert r["number"] == 7 and not ex["other"] and not ex["total"]
            assert ex["issues"] == [["skipped", [], ["dask"]]]
            findings["optional_dependency"] += 1
    assert not original and sum(findings.values()) == 3
    return dict(findings)


def diagnostics(frame, old, links, ref, controls):
    changes = constant("after_diagnosis.py", "CHANGES")
    adapted = constant("after_diagnosis.py", "ADAPTED")
    first = constant("choice_checks.py", "START")
    last = constant("choice_checks.py", "END")
    assert changes.keys() == adapted.keys()
    rows_ = records("after-interfaces")
    by = index(rows_, lambda r: (r["number"], r["id"], r["phase"], r["rev"], r["kind"]))
    out = {}
    for n, steps in changes.items():
        past = old[n]
        k = past["id"]
        probe = digest(first + textwrap.indent(adapted[n], "    ") + last)

        def state(key, phase, rev, gap, variant=EMPTY, kind="adapted"):
            r = by.pop((n, key, phase, rev, kind))
            assert (r["intervening"], r["variant"]) == (gap, variant)
            assert r["environment"] == frame[key]["environment"]
            assert r["probe"] == (probe if kind == "adapted" else past["probe"])
            assert set(r["results"]) <= OBSERVED
            return stable(r["results"])

        result = dict(
            baseline=state(k, "baseline", past["base"], 0),
            accepted=state(k, "accepted", past["base"], 0, controls[n, "accepted"]["variant"]),
            integration=state(k, "integration", past["landing"], 0),
            transitions=[],
        )
        for sha in steps:
            gap = by[n, k, "transition", sha, "frozen"]["intervening"]
            prior = [
                r["rev"]
                for r in rows_
                if r["number"] == n
                and r["phase"] == "previous"
                and r["kind"] == "frozen"
                and r["intervening"] == gap - 1
            ]
            assert len(prior) == 1 and gap >= 1
            record = dict(change=sha, prior=prior[0], gap=gap)
            for kind in ["frozen", "adapted"]:
                record[kind] = [
                    state(k, "previous", prior[0], gap - 1, kind=kind),
                    state(k, "transition", sha, gap, kind=kind),
                ]
            result["transitions"].append(record)
        for phase in ("opening", "solution"):
            series = {}
            for (key, job), link in links.items():
                if key != n:
                    continue
                v = EMPTY if phase == "opening" else ref[job]
                series[job] = state(job, phase, link["base"], link["intervening"], v)
            result[phase] = Counter(series.values())
            result[phase + "_departures"] = {k: v for k, v in series.items() if v != "pass"}
        out[str(n)] = result
    assert not by
    return out


def verdict(r, selector):
    name = r["status"]
    if name not in ("ran", "collection"):
        assert name in {"unsafe", "timeout", "unavailable", "no_file", "test_patch_conflict"}
        return name
    assert set(r["outcomes"]) <= {selector}
    assert (name == "ran") == (r["exit"] in (0, 1))
    if not r["outcomes"] and r["exit"] == 5:
        return "not_collected"
    if name == "collection":
        return "collection"
    q = r["outcomes"].get(selector, "not_collected")
    if q == "passed" and r["exit"]:
        return "other_failure"
    assert q != "failed" or r["exit"] == 1
    return q


def selectors(frame, old, links, ref, controls):
    controls_ = records("after-selector-controls")
    alters = records("after-selector-alterations")
    assert len(controls_) == 440 and all(r["mode"] == "solution" for r in controls_)
    assert all(r["mode"] in ("opening", "submission", "undo") for r in alters)
    exams = index(controls_ + alters, lambda r: (r["number"], r["id"], r["mode"], r["variant"]))
    files = {}

    def take(n, k, mode, v):
        r = exams.pop((n, k, mode, v))
        assert r["rev"] == frame[k]["base"] and r["test"] == frame[k]["test"]
        assert r["earlier"] == old[n]["id"] and r["selector"] == controls[n, "accepted"]["selector"]
        assert r["reversal"] == (old[n]["forward"] if mode == "undo" else "")
        assert r["program"] == RUNNER and SHA.fullmatch(r["program"])
        paths = r["later_files"]
        assert paths and sorted(set(paths)) == paths and files.setdefault(k, paths) == paths
        return stable([verdict(x, r["selector"]) for x in r["runs"]])

    pairs = index(rows("after-pairs"), lambda r: (int(r["number"]), r["id"]))
    assert pairs.keys() == links.keys()
    table = []
    for (n, k), r in pairs.items():
        pre = take(n, k, "solution", ref[k])
        state = r["undo"]
        post = take(n, k, "undo", ref[k]) if state not in ("", "patch_conflict") else ""
        overlap = int(controls[n, "accepted"]["selector"].split("::")[0] in files[k])
        lost = division(state) in ("fail", "exception")
        table.append(
            dict(
                number=n,
                id=k,
                earlier=r["earlier"],
                repo=r["repo"],
                shared=int(r["shared"]),
                exact=int(r["exact"]),
                file=int(r["file"]),
                before=r["before"],
                result=r["result"],
                undo=state,
                gate=r["gate"],
                lost=int(lost),
                missed=int(lost and r["gate"] == "reproduced"),
                selected_file=overlap,
                control=pre,
                altered=post,
                detected=int(pre == "passed" and post == "failed"),
            )
        )
    actual = {}
    later = {
        (name, r["id"], int(r["copy"]), r["arm"]): r
        for name in ["field", "strong", "local", "direct", "triage"]
        for r in rows(name + "-repairs")
    }
    for r in rows("after-changes"):
        if r["grade"] == "0":
            continue
        n, k, v = int(r["number"]), r["id"], r["variant"]
        case = actual.setdefault((n, k), dict(number=n, id=k, control="", attempts=[]))
        if not case["control"]:
            case["control"] = take(n, k, "opening", EMPTY)
        saved = later[r["panel"], k, int(r["copy"]), r["arm"]]
        assert saved["resolved"] == "1"
        prior = next((a for a in case["attempts"] if a["variant"] == v), None)
        checked = prior["observed"] if prior else take(n, k, "submission", v)
        case["attempts"].append(
            dict(
                panel=r["panel"],
                arm=r["arm"],
                copy=r["copy"],
                double=saved["double"],
                variant=v,
                observed=checked,
                result=r["result"],
            )
        )
    assert not exams
    return table, list(actual.values())


def summary(table):
    stats = {}
    for name, choose in [
        ("all", lambda r: True),
        ("applied", lambda r: bool(r["altered"])),
        ("lost", lambda r: r["lost"]),
        ("missed", lambda r: r["missed"]),
        (
            "caught",
            lambda r: r["lost"] and r["gate"] in {"regression_or_other_failure", "no_exact_flip"},
        ),
        ("detected", lambda r: r["detected"]),
        ("rescued", lambda r: r["detected"] and r["missed"]),
        ("unchanged", lambda r: r["undo"] == "pass"),
    ]:
        selected = [r for r in table if choose(r)]
        c = Counter(
            n=len(selected),
            choices=len({r["number"] for r in selected}),
            jobs=len({r["id"] for r in selected}),
        )
        for r in selected:
            for group in ["shared", "file", "exact", "lost", "missed", "selected_file", "detected"]:
                c[group] += r[group]
            for group in ["control", "altered", "gate"]:
                c[group + "/" + r[group]] += 1
            c["reason/" + division(r["undo"])] += 1
            if r["detected"]:
                c["detected/" + division(r["undo"])] += 1
        stats[name] = c
    return stats


def adapted_results(frame, links, ref, variants, diag):
    """Replace the four checks for a sensitivity, preserving all original submissions."""
    benchmark = index(
        records("after-interfaces"),
        lambda r: (r["number"], r["id"], r["phase"], r["rev"], r["kind"]),
    )
    altered = index(records("after-adjusted"), lambda r: (r["number"], r["id"], r["variant"]))
    assert len(altered) == 252
    frozen = {
        (r["number"], r["id"], r["variant"]): stable([z["status"] for z in r["runs"]])
        for r in records("after-variants")
    }
    exposed = defaultdict(list)
    for r in records("after-inputs"):
        if r["panel"] != "reference":
            exposed[r["id"]].append(r)
    results = defaultdict(Counter)
    old = index(rows("after-pairs"), lambda r: (int(r["number"]), r["id"]))
    for (n, k), link in links.items():
        revise = str(n) in diag
        if revise:
            assert not diag[str(n)]["opening_departures"]
            assert not diag[str(n)]["solution_departures"]
            base = benchmark[n, k, "solution", frame[k]["base"], "adapted"]
            assert stable(base["results"]) == "pass"
        data = old[n, k]
        fresh = {}
        for v in variants[k]:
            prior = data["result"] if v == ref[k] else frozen[n, k, v]
            updated = prior
            if revise:
                if v == ref[k]:
                    updated = "pass"
                else:
                    record = altered.pop((n, k, v))
                    assert set(record["results"]) <= OBSERVED
                    assert record == dict(
                        base, variant=v, phase="submission", results=record["results"]
                    )
                    updated = stable(record["results"])
            fresh[v] = (prior, updated)
        for key, valid, idx in [
            ("frozen", data["before"] == "pass", 0),
            ("adjusted", revise or data["before"] == "pass", 1),
        ]:
            if not valid:
                continue
            for grade in (0, 1):
                subset = [r for r in exposed[k] if r["grade"] == grade]
                if not subset:
                    continue
                tag = key + "/" + str(grade)
                c = results[tag]
                c["pairs"] += 1
                c["assigned"] += len(subset)
                for r in subset:
                    s = fresh[r["variant"]][idx] if r["variant"] else "absent"
                    c["assigned/" + s] += 1
                for v in {r["variant"] for r in subset if r["variant"]}:
                    c["distinct"] += 1
                    c["distinct/" + fresh[v][idx]] += 1
                    if revise:
                        c["adapted-set"] += 1
                        c["adapted-set/" + fresh[v][idx]] += 1
                        if data["before"] == "pass" and fresh[v][0] != fresh[v][1]:
                            c["difference-on-common"] += 1
    assert not altered
    return results


def main(args):
    _, controls, programs = calibration()
    frame, old, links = schedule(programs, controls)
    ref, _, _, _, variants = inputs({k for n, k in links}, controls)
    diag = diagnostics(frame, old, links, ref, controls)
    if args.interfaces:
        print(json.dumps(diag, indent=2))
        return
    table, actual = selectors(frame, old, links, ref, controls)
    aggregate = summary(table)
    per_choice = defaultdict(list)
    for r in table:
        per_choice[r["number"]].append(r)
    stats = dict(
        diagnoses=diag,
        uncollected=uncollected(),
        sensitivity=adapted_results(frame, links, ref, variants, diag),
        overall=aggregate,
        actual=actual,
        choices={str(n): summary(records_) for n, records_ in per_choice.items()},
    )
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    check("after-detection.csv", buf.getvalue(), args.write)
    check("after-detection.json", json.dumps(stats, indent=2, sort_keys=True) + "\n", args.write)
    for name, facts in aggregate.items():
        print(name, dict(facts))
    print(len(actual), "distinct older choice and job pairs with departures after a passing grade")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--interfaces", action="store_true")
    main(p.parse_args())
