"""Regrade the two reversed calls and distinguish their contracts."""

import argparse
import json
from collections import defaultdict

from specification import digest, plan
from test_evidence import SHA, assess, symbols
from ticket_paths import emit_table
from verify import records, rows

FIRST, SECOND = "sympy__sympy-21662", "sympy__sympy-23372"
ARMS = ("archive", "summary", "source")
V = "sympy/physics/vector/"


def configs():
    a, b = records("order-plan")
    assert a["id"] == FIRST and b["id"] == SECOND and a["probe"] == b["probe"]
    assert SHA.fullmatch(a["probe"])
    reference = {r["id"]: r for r in records("after-frame")}
    assert reference[SECOND]["start"] - reference[FIRST]["end"] == 616
    edits = {(r["id"], r["arm"]): r for r in rows("ticket-repairs")}
    forms = set(ARMS) | {arm + "_changed" for arm in ARMS} | {"opening", "integrated"}
    for v in (a, b):
        k = v["id"]
        year = int(k == SECOND)
        fixture = reference[k]
        assert fixture["base"] == v["base"] and fixture["test"] == v["fixture"]
        assert [v["site"]] == fixture["files"]
        (origin,) = [r for r in rows("public-sources") if r["id"] == k]
        assert origin["code_sha"] == v["patch"]
        (accepted,) = [
            r for r in records("after-inputs") if r["id"] == k and r["arm"] == "accepted"
        ]
        assert accepted["variant"] == v["forms"]["integrated"]["digest"]
        assert set(v["forms"]) == forms | ({"transport"} if year else set())
        for arm, r in v["forms"].items():
            if arm in ARMS:
                assert edits[k, arm]["patch"] == r["digest"]
            assert SHA.fullmatch(r["digest"]) and SHA.fullmatch(r["parsed"])
        files = v["source"]
        assert len(files) == 4 and all(SHA.fullmatch(f["digest"]) for f in files.values())
        frame = files[V + "frame.py"]["hits"]
        ft = files[V + "tests/test_frame.py"]["hits"]
        assert ft["old_check"] == [[412], [416]][year]
        assert frame["raise_frame"] == [[1433], [1453]][year]
        assert frame.get("swap", []) == [[], [660]][year]
        assert ft.get("old_swap", []) == [[], [464]][year]
        assert "new_test" not in files[V + "tests/test_vector.py"]["hits"]
    return a, b


def outcomes():
    trials = {}
    for r in records("order-trials"):
        key = (r["id"], r["arm"], r["kind"], r["trial"])
        assert key not in trials
        trials[key] = r
    targets = {r["id"]: (r, t, c) for r, t, c in plan()}
    out = []
    for v in configs():
        k = v["id"]
        checksum = digest(json.dumps(v, sort_keys=True, separators=(",", ":")))
        job, record, control = targets[k]
        baseline = {r["patch"]: r["trials"] for r in record["submissions"]}
        for arm, d in v["forms"].items():

            def grab(kind):
                pair = [trials.pop((k, arm, kind, i)) for i in [1, 2]]
                assert all(r["setup"] == checksum for r in pair)
                return [r["result"] for r in pair]

            tests, probes = grab("test"), grab("probe")
            pair = [assess(record["roles"], control["before"], test) for test in tests]
            earlier = (
                baseline[d["digest"]]
                if arm in ARMS
                else (
                    [control["before"]] * 2
                    if arm == "opening"
                    else [control["after"]] * 2
                    if arm == "integrated"
                    else None
                )
            )
            r = dict(
                id=k,
                arm=arm,
                same_as=" ".join(
                    q for q, b in v["forms"].items() if q != arm and b["parsed"] == d["parsed"]
                ),
                stable=int(tests[0] == tests[1] and probes[0] == probes[1]),
                matches=int(earlier == tests) if earlier else "",
                full=sum(g["resolved"] for g in pair),
                selected=sum(symbols(x, len(record["names"]))[job["index"]] == "p" for x in tests),
                lost=max(g.get("lost", -1) for g in pair),
            )
            primary = probes[0]
            for check in (
                "normal",
                "swapped",
                "symbolic",
                "symbolic_rev",
                "invalid",
                "derivative",
                "reverse",
                "helper",
            ):
                if "error" in primary:
                    r[check] = "unavailable"
                    continue
                cell = primary[check]
                if "error" in cell:
                    r[check] = cell["error"]
                    assert cell["type_error"] == (cell["error"] in ("VectorTypeError", "TypeError"))
                else:
                    r[check] = "match" if cell["value"] else "wrong"
                r[check + "_warnings"] = len(cell["warnings"])
            out.append(r)
    assert not trials
    return out


def returned():
    visible = {
        (x["id"], x["arm"]): x["session"]
        for x in rows("ticket-repairs")
        if x["id"] in (FIRST, SECOND)
    }
    assert len(visible) == 6
    out = []
    for sample in records("order-returns"):
        k, arm = sample["id"], sample["arm"]
        assert visible.pop((k, arm)) == sample["session"]
        items = sample["events"]
        assert items and items[0]["early"]
        assert sample["inputs"].keys() == {"note", "issue", "discussion"}
        r = dict(id=k, arm=arm, **{q: " ".join(a) for q, a in sample["inputs"].items()})
        for name, early in [("before", True), ("after", False)]:
            part = [h for h in items if h["early"] == early]
            r[name] = len(part)
            r[name + "_short"] = sum(bool(h["truncated"]) for h in part)
            r[name + "_failed"] = sum(bool(h["failed"]) for h in part)
            for field in ("action", "result", "hook"):
                points = defaultdict(list)
                for i, h in enumerate(part, 1):
                    assert SHA.fullmatch(h[field]["digest"])
                    if not h["failed"]:
                        for word in h[field]["found"]:
                            points[word].append(str(i))
                r[name + "_" + field] = " ".join(
                    key + "@" + ",".join(calls) for key, calls in sorted(points.items())
                )
        out.append(r)
    assert not visible
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    seq = outcomes()
    emit_table("order-cases", seq, a.write)
    emit_table("order-display", returned(), a.write)
    print(len(seq), "versions checked.", sum(v["stable"] for v in seq), "stable.")
