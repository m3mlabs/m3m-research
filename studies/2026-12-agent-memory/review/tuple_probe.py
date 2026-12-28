"""Audit the two spellings of single-item unpacking, the controls and all repairs."""

import argparse
import ast
import json
from collections import Counter

from specification import digest, plan
from test_evidence import PANELS, SHA, assess, symbols
from threads import check
from ticket_paths import emit_table
from verify import records, rows

ID = "hypothesisworks__hypothesis-3237"
INPUTS = ("opening", "integrated")
SPELLINGS = {"plain": "v1", "tuple": "(v1,)", "comma": "v1,"}


def categories():
    strings = {name: token + " = state.populate_bundle()" for name, token in SPELLINGS.items()}
    parsed = {k: ast.dump(ast.parse(x), include_attributes=False) for k, x in strings.items()}
    assert parsed["comma"] == parsed["tuple"] != parsed["plain"]
    return {digest(line): name for name, line in strings.items()}


def schedule():
    (fixed,) = records("tuple-plan")
    assert (
        fixed["id"] == ID
        and len(fixed["programs"]) == 5
        and all(SHA.fullmatch(x) for x in fixed["programs"])
    )
    (case,) = [x for x in records("specification-traces") if x["id"] == ID]
    assert (
        case["number"] == 153
        and case["sites"]["source"][0] == 248
        and case["fixture"] == fixed["fixture"]
    )
    (ref,) = [x for x in records("after-frame") if x["id"] == ID]
    assert ref["base"] == case["base"]
    assert fixed["assignments"][0] == dict(
        panel="opening", arm="", copy=0, patch="", variant=digest("{}")
    )
    second = fixed["assignments"][1]
    (source,) = [x for x in rows("public-sources") if x["id"] == ID]
    (integrated,) = [x for x in records("after-inputs") if x["id"] == ID and x["arm"] == "accepted"]
    assert second["patch"] == source["code_sha"] and second["panel"] == "integrated"
    assert second["variant"] == integrated["variant"] and source["tests_sha"] == ref["test"]
    expected = {
        (p, r["arm"], int(r.get("copy", 0))): r
        for p in PANELS
        for r in rows(p + "-repairs")
        if r["id"] == ID
    }
    assert len(expected) == 26
    checked = {}
    for r in fixed["assignments"][2:]:
        v = expected.pop((r["panel"], r["arm"], r["copy"]))
        assert r["patch"] == v["patch"]
        if not r["patch"]:
            assert not r["variant"] and v["status"] == "parse"
        else:
            assert SHA.fullmatch(r["variant"])
            if r["panel"] in ("ticket", "field"):
                assert r["patch"] == r["variant"]
            assert checked.setdefault(r["patch"], r["variant"]) == r["variant"]
    assert not expected
    return fixed


def trials(fixed):
    test, src, ctl = next(g for g in plan() if g[0]["id"] == ID)
    setups = {r["variant"] for r in fixed["assignments"] if r["variant"]}
    names = categories()
    checksum = digest(json.dumps(fixed, sort_keys=True, separators=(",", ":")))
    results = {}
    for rec in records("tuple-trials"):
        k, kind, n = key = rec["variant"], rec["method"], rec["trial"]
        assert (
            k in setups
            and n in (1, 2)
            and kind in ("exact", "syntax", "demo")
            and key not in results
        )
        assert rec["setup"] == checksum
        out = rec["result"]
        if kind == "demo":
            if "error" not in out:
                assert set(out) == SPELLINGS.keys()
                for form, v in out.items():
                    if "error" in v:
                        continue
                    assert v["integer"] == v["failed"] == (form != "plain")
                    assert v["kind"] == ("MultipleResults" if form == "plain" else "int")
            results[key] = dict(
                demo=int("error" not in out and all("error" not in v for v in out.values()))
            )
            continue
        labels = symbols(out, len(src["names"]))
        verdict = assess(src["roles"], ctl["before"], out)
        passed = labels[test["index"]] == "p"
        hit = rec["printed"]
        assert len(hit) <= 1
        form = "absent"
        match = False
        if hit:
            form = names.get(hit[0]["digest"], "other")
            match = hit[0]["same"]
            if form != "other":
                assert match == (form != "plain")
        assert not passed or (match and (kind == "syntax" or form == "tuple"))
        other = labels[: test["index"]] + labels[test["index"] + 1 :]
        results[key] = dict(
            form=form,
            states=out.get("states", ""),
            parsed=int(match),
            passed=int(passed),
            full=verdict["resolved"],
            lost=verdict.get("lost", ""),
            other=other,
        )
    assert len(results) == 6 * len(setups)
    standard = {}
    for r in src["submissions"]:
        pair = tuple(x.get("states", "") for x in r["trials"])
        standard.setdefault(r["patch"], []).append(pair)
    table = []
    for r in fixed["assignments"]:
        k = r["variant"]
        if not k:
            table.append(dict(**r, form="unsubmitted"))
            continue
        matrix = {m: [results[k, m, n] for n in (1, 2)] for m in ("exact", "syntax", "demo")}
        exact, syntax = matrix["exact"], matrix["syntax"]
        others = [d["other"] for d in exact + syntax]
        forms = [d["form"] for d in exact + syntax]
        row = dict(
            **r,
            form=forms[0],
            stable_form=int(len(set(forms)) == 1),
            stable_other=int(len(set(others)) == 1),
            failed_elsewhere=others[0].count("f"),
            demo=sum(d["demo"] for d in matrix["demo"]),
        )
        for m in ("exact", "syntax"):
            for s in ("passed", "full"):
                row[m + "_" + s] = sum(t[s] for t in matrix[m])
            row[m + "_stable"] = int(matrix[m][0] == matrix[m][1])
        original = standard.get(r["patch"], [])
        if r["panel"] not in INPUTS:
            assert original
            current = tuple(t["states"] for t in exact)
            row["matches"] = int(all(current == pair for pair in original))
        table.append(row)
    return table


def report(seq):
    submitted = [r for r in seq if r["variant"]]
    return dict(
        n=len(seq),
        submitted=len(submitted),
        distinct=len({r["variant"] for r in submitted}),
        distinct_full=len({r["variant"] for r in submitted if r["syntax_full"] == 2}),
        residual_failures=Counter(r["failed_elsewhere"] for r in submitted),
        forms=Counter(r["form"] for r in seq),
        **{
            key: sum(r[key] == 2 for r in submitted)
            for key in ("exact_passed", "syntax_passed", "exact_full", "syntax_full", "demo")
        },
        **{
            "failed_" + key: sum(not r.get(key, 1) for r in submitted)
            for key in ("stable_other", "stable_form", "exact_stable", "syntax_stable", "matches")
        },
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    seq = trials(schedule())
    emit_table("tuple-checks", seq, args.write)
    groups = {p: [r for r in seq if r["panel"] == p] for p in INPUTS + PANELS}
    groups["opus"] = [
        r for r in seq if r["panel"] in ("strong", "triage", "ticket", "replication", "field")
    ]
    groups["qwen"] = [r for r in seq if r["panel"] in ("local", "direct")]
    groups["all"] = seq[2:]
    out = {k: report(v) for k, v in groups.items()}
    check("tuple-results.json", json.dumps(out, indent=2, sort_keys=True) + "\n", args.write)
    print(out["opus"], out["qwen"])


if __name__ == "__main__":
    main()
