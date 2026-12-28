"""Verify the crossed guard experiment and its separate, post-result solver checks."""

import argparse
import json
from collections import Counter

from test_evidence import PANELS, SHA
from threads import check
from ticket_paths import emit_table
from verify import load, records, rows

KEY = "sympy__sympy-21602"
MODES = ["opening", "python_cast", "python_keep", "sympy_cast", "sympy_keep"]
ONE = "FiniteSet((1,))"
BOTH = "FiniteSet((1, 2))"
WANT = dict(
    same=ONE,
    scaled=ONE,
    inconsistent="EmptySet",
    pair_same=BOTH,
    pair_scaled=BOTH,
    pair_inconsistent="EmptySet",
    root=ONE,
    ticket="FiniteSet((-1/2, 3/2))",
)


def grade(out):
    facts = out["facts"]
    assert [r["name"] for r in facts] == ["Zero", "One", "BooleanFalse", "BooleanTrue"]
    for i, row in enumerate(facts):
        assert row["py"] and row["sp"] == (i >= 2)
        assert row["coerced"] == bool(i % 2) and row["identity"] is False
    table = {}
    for a in out["cases"]:
        f = a["function"]
        v = table.setdefault(f, {})
        name = a["name"]
        assert name not in v
        assert ("actual" in a) != ("error" in a)
        v[name] = a.get("actual") or a["error"]
        assert (v[name] == WANT[name]) == a["success"]
    assert list(table) == ["substitution", "nonlinsolve"]
    assert all(list(v) == list(WANT) for v in table.values())
    assert table["substitution"] == table["nonlinsolve"]
    got = table["substitution"]
    return dict(hits=sum(got[k] == v for k, v in WANT.items()), **got)


def crossed(case):
    seq = records("residual")
    schedule = [
        (kind, n, m)
        for kind in ("trace", "small")
        for n, order in enumerate((MODES, MODES[::-1]))
        for m in order
    ]
    assert len(seq) == len(schedule) == 20
    (stop,) = load("ticket-stop")["stops"]
    assert stop["role"] == "-" and not stop["target"]
    first = {}
    signature = {}
    summary = []
    cases = {}
    for x, (kind, n, m) in zip(seq, schedule):
        assert (kind, n, m) == (x["kind"], x["rep"], x["mode"])
        assert x["base"] == case["base"] and x["focus"] == stop["name"]
        assert x["matches"] == dict(archive=["python_cast"], summary=["sympy_cast"], source=[])
        assert SHA.fullmatch(x["body"]) and signature.setdefault(m, x["body"]) == x["body"]
        out = x["output"]
        assert out == first.setdefault((kind, m), out)
        if kind == "small":
            cases[m] = grade(out)
            continue
        if "code" in out:
            assert out["code"] == -24 and "outcomes" not in out
            outcome = "stopped"
        else:
            assert out["exit"] == 0 and list(out["outcomes"]) == [x["focus"]]
            outcome = out["outcomes"][x["focus"]]
        log = out["steps"]
        assert 0 < len(log) <= 64
        for t, zero, one, result, delete in log:
            assert (t == "Zero") == zero and (t == "One") == one
            assert not delete or result == "bool"
        if n == 0:
            summary.append(
                dict(
                    mode=m,
                    outcome=outcome,
                    observed=len(log),
                    zeros=sum(r[1] for r in log),
                    ones=sum(r[2] for r in log),
                    drop_zero=sum(r[1] and r[4] for r in log),
                    drop_other=sum(not r[1] and r[4] for r in log),
                )
            )
    assert len(set(signature.values())) == len(MODES)
    return [dict(**r, **cases[r["mode"]]) for r in summary], cases


def submitted(case, outcomes):
    raw = records("solver-edits")
    keys = sorted({d["patch"] for d in case["submissions"]} | {"integrated", "opening"})
    assert len(raw) == len(keys) * 2
    order = [(i, k) for i, q in enumerate([keys, keys[::-1]]) for k in q]
    edits = {}
    syntax = {}
    for row, (i, key) in zip(raw, order):
        assert row["key"] == key and row["rep"] == i and SHA.fullmatch(row["body"])
        match = row["match"]
        assert SHA.fullmatch(row["syntax"]) and syntax.setdefault(row["syntax"], match) == match
        got = grade(row["output"])
        if match:
            assert got == outcomes[match]
        clean = {k: v for k, v in row.items() if k != "rep"}
        assert edits.setdefault(key, clean) == clean
    assert edits["opening"]["match"] == "opening" and edits["integrated"]["match"] == "python_keep"
    tab = []
    for panel in PANELS:
        for r in rows(panel + "-repairs"):
            if r["id"] != KEY:
                continue
            k = r["patch"]
            result = dict(
                panel=panel,
                arm=r["arm"],
                copy=r.get("copy", 0),
                submission=k,
                status=r["status"],
                whole=r["resolved"],
            )
            if not k:
                assert not int(r["resolved"])
            else:
                e = edits[k]
                result.update(file=e["body"], match=e["match"], **grade(e["output"]))
            tab.append(result)
    assert {r["submission"] for r in tab if r["submission"]} == set(keys) - {
        "integrated",
        "opening",
    }
    assert (
        next(r for r in tab if r["panel"] == "ticket" and r["arm"] == "archive")["match"]
        == "python_cast"
    )
    assert (
        next(r for r in tab if r["panel"] == "ticket" and r["arm"] == "summary")["match"]
        == "sympy_cast"
    )
    return tab


def routes():
    traced = {r["arm"]: r for r in records("ticket-returns") if r["id"] == KEY}
    later = {r["arm"]: r["places"] for r in records("solver-precedent")}
    answer = {}
    for obj in records("solver-returns"):
        arm = obj["arm"]
        linked = traced[arm]
        assert obj["session"] == linked["session"]
        assert len(obj["returns"]) == len(linked["returns"])
        active = []
        for pos, (entry, t) in enumerate(zip(obj["returns"], linked["returns"])):
            assert entry["tool"] == t["tool"] and entry["early"] == t["before"] and pos == t["step"]
            if any(
                set(entry[k]) & {"filename", "first", "second"}
                for k in ("action", "result", "hook")
            ):
                active.append(pos)
        hits = {}
        for event in later[arm]:
            i = event["step"]
            recorded = linked["returns"][i]
            assert event["file"] == "sympy/solvers/solvers.py"
            assert recorded["before"] and recorded["tool"] == event["tool"]
            assert recorded["ordinary_sha"] == event["digest"]
            for line in event["lines"]:
                hits.setdefault(str(line), []).append(i)

        def early(needle, key):
            return [i for i, o in enumerate(obj["returns"]) if o["early"] and needle in o[key]]

        assert early("sympy", "result") == hits.get("265", [])
        answer[arm] = dict(
            numbers=active,
            direct=len(obj["direct"]),
            precedent=hits,
            words=early("python_words", "hook"),
            pair=early("python", "result"),
            missing=linked["no_return"],
            clipped=sum(v["early"] and v["truncated"] for v in obj["returns"]),
        )
    assert len(answer) == 3
    return answer


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    (case,) = [v for v in records("test-evidence") if v["id"] == KEY]
    summary, values = crossed(case)
    tab = submitted(case, values)
    output = dict(
        submissions=len(tab),
        omitted=sum(not r["submission"] for r in tab),
        unique=len(set(r["submission"] for r in tab if r["submission"])),
        pass_early=sum(int(r["whole"]) for r in tab),
        pass_contradiction=dict(Counter(r["inconsistent"] for r in tab if int(r["whole"]))),
        same=dict(Counter(r["same"] for r in tab if r["submission"])),
        routes=routes(),
    )
    print(output)
    emit_table("residual", summary, args.write)
    emit_table("solver-edits", tab, args.write)
    check("solver-audit.json", json.dumps(output, indent=2, sort_keys=True) + "\n", args.write)


if __name__ == "__main__":
    main()
