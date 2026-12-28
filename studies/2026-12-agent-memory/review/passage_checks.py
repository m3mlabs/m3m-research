"""Check the six paired predictions without evaluating archived code or importing it."""

import argparse
import ast
import json
import re
from collections import Counter

from specification import digest
from threads import check
from verify import PAPER, records

SCHEDULE = {108: "bl", 134: "bi", 160: "bil", 169: "bl", 178: "bl", 193: "bi"}
HEX = re.compile("[a-f0-9]{64}")


def constants():
    path = PAPER.parent / "paper_lab/passage_checks.py"
    tree = ast.parse(path.read_text(encoding="utf8"))
    chosen = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            k = node.targets[0].id
            if k == "INPUTS":
                fields = node.value.values[0]
                assert fields.func.id == "dict" and not fields.args
                node.value.values[0] = ast.Dict(
                    [ast.Constant(k.arg) for k in fields.keywords],
                    [k.value for k in fields.keywords],
                )
            chosen[k] = ast.literal_eval(node.value)
    assert list(chosen["INPUTS"]) == list(chosen["SOURCES"]) == list(SCHEDULE)
    return chosen


def readings():
    jobs = records("passage-checks")
    spec = constants()
    cases = {x["number"]: x for x in records("before-question")}
    order = [
        (q, k)
        for q, seq in SCHEDULE.items()
        for k in ("base", "intervention", "landing")
        if k[0] in seq
    ]
    assert [(r["question"], r["version"]) for r in jobs] == order
    seen = {}
    for r in jobs:
        q = r["question"]
        stage = r["version"]
        info = cases[q]
        base = info["landing" if stage == "landing" else "base"]
        assert r["head"] == base and r["cutoff"] == info["cut"]
        assert r["assignment"] == info["task"] and r["repo"] == info["project"]
        assert r["file"] == spec["SOURCES"][q] and r["script"] == digest(spec["PROGRAM"])
        data = json.dumps(spec["INPUTS"][q], sort_keys=True, separators=(",", ":"))
        assert r["input_hash"] == digest(data)
        assert re.fullmatch("[a-f0-9]{40}", r["tree"])
        assert all(HEX.fullmatch(r[k]) for k in ("edited_hash", "base_hash"))
        assert (r["edited_hash"] != r["base_hash"]) == (stage == "intervention")
        if stage == "intervention":
            for field in ("tree", "base_hash", "input_hash", "tests"):
                assert r[field] == seen[q, "base"][field]
        t = r["tests"]
        if q in spec["TESTS"]:
            which, name, spans = spec["TESTS"][q]
            assert t["head"] == info[which] and t["name"] == name
            assert list(map(tuple, t["spans"])) == spans
            assert len(t["samples"]) == len(spans)
            assert all(HEX.fullmatch(s) for s in t["samples"] + [t["source"]])
            if stage != "base":
                assert t == seen[q, "base"]["tests"]
        else:
            assert t is None
        a, b = r["checks"]
        assert a["repeat"] == 1 and b == dict(a, repeat=2)
        result = a["result"]
        expected = dict(python="3.9.25", package="attr")
        if q != 108:
            expected.update(package="sympy", integer="int", mpmath="1.3.0")
        assert result["info"] == expected
        stdout = "\n__RESULT__" + json.dumps(result, sort_keys=True) + "\n"
        assert digest(stdout) == a["stdout"]
        seen[q, stage] = r
    return {k: r["checks"][0]["result"]["out"] for k, r in seen.items()}, spec["INPUTS"][134]


def polarity(values, inputs):
    assert sorted(values) == sorted(inputs)
    signs = ["positive", "negative"]
    test = {}
    out = Counter(pairs=len(inputs))
    for name, r in values.items():
        assert all(type(r[s]["choice"]) is bool for s in signs)
        out["successes"] += sum(r[s]["equal"] for s in signs)
        out["different_extraction"] += r["positive"]["equal"] != r["negative"]["equal"]
        test[name] = [r[s]["choice"] for s in signs]
        out["different_result"] += test[name][0] != test[name][1]
    return dict(out), test


def analyze():
    r, names = readings()
    d = {}
    for stage in ("base", "landing"):
        a = r[108, stage]
        assert a["doc_denies_removal"] and a["original"] == [1, 2]
        assert a["assoc"]["result"] == [1, 7] and a["assoc"]["distinct"]
        assert a["evolve"]["result"] == "TypeError"
        assert a["assoc"]["warnings"] == (
            [dict(category="DeprecationWarning", removal=True)] if stage == "base" else []
        )
    d[108] = dict(copy=["assoc"], rejected=["evolve"], changed="warning")
    x, base = polarity(r[134, "base"], names)
    y, always = polarity(r[134, "intervention"], names)
    d[134] = dict(before=x, after=y, changed=[n for n in names if base[n] != always[n]])
    assert base["x * y"] == always["x * y"] == [False, True]
    assert y["successes"] == 2 * len(names)
    before, after = [r[160, k] for k in ("base", "intervention")]
    assert before["depth"] == [0, 0, 2] and after["depth"] == [1, 1, 2]
    assert before["match"] == "[-2, 2*I, 3]" and after["match"] == "[-2, 2, -3]"
    assert not before["square"] and not before["principal"]
    assert after["square"] and after["principal"] and not after["opposite"]
    assert after == r[160, "landing"]
    d[160] = dict(original=before["result"], repaired=after["result"])
    x = r[169, "base"]
    assert x == r[169, "landing"] and x["later_test"] == "pass"
    assert x["queried"]["direct"] == x["oriented"]["direct"] == x["oriented"]["cached"] == ["C"]
    assert x["collapsed"]["direct"] == x["queried"]["cached"] == ["C", "A"]
    assert x["queried"]["path"] == x["oriented"]["path"] == ["D", "C", "B", "A"]
    assert x["collapsed"]["path"] == ["D", "A"]
    assert x["product_matches"] and x["value_matches"]
    d[169] = dict(edges=[len(x[k]["path"]) - 1 for k in ("queried", "collapsed")], same_matrix=True)
    for n, stage in enumerate(["base", "landing"]):
        x = r[178, stage]
        assert x["eq"] == [not n] * 3 + [True]
        assert x["neq"] == [not z for z in x["eq"]]
        assert x["examples"] == [[True, True, not n]] * 6
    d[178] = dict(positive_tests=[6, 6], wrong_accepted=[6, 0])
    assert r[193, "base"] == dict(control=True, test1="pass", test2="pass")
    y = r[193, "intervention"]
    assert y["control"] and y["test1"] == y["test2"] == "NotImplementedError"
    d[193] = dict(solved=[2, 0], control=[True, True])
    return d


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    result = analyze()
    check("passage-results.json", json.dumps(result, sort_keys=True, indent=2) + "\n", a.write)
    print(result)
