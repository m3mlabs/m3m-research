"""Join the original assignments, file replacements and test states from the opening."""

import re

from after_frame import EMPTY, index
from test_evidence import SHA, label, symbols
from ticket_paths import ARMS
from verify import records, rows


def reading(group, start):
    """Require two passing executions and preservation of each stable opening test."""
    r1, r2 = group
    candidate = list(zip(r1["states"], r2["states"]))
    failed = sum(candidate[i] == ("f", "f") for i in start)
    held = sum(candidate[i] == ("p", "p") for i in start)
    clean = all(x["exit"] == 0 for x in group)
    if error := next((x["error"] for x in group if x["error"]), ""):
        result = error
    elif not start:
        result = "no_baseline"
    elif failed:
        result = "detected"
    elif clean and held == len(start):
        result = "pass"
    else:
        result = "unclear"
    return dict(
        earlier=result,
        held=held,
        failed=failed,
        absent=sum("-" in candidate[i] for i in start),
        changed=sum(a != b for a, b in candidate),
        differ=int(r1 != r2),
        clean=int(clean),
    )


def rebuild(row):
    names = row["selectors"]
    assert names == sorted(set(names)) and all(SHA.fullmatch(h) for h in names)
    selected, available = row["selected"], row["available"]
    assert selected and selected == sorted(set(selected)) and available == sorted(set(available))
    assert set(available) <= set(selected)
    assert all(re.fullmatch(r"[\w][\w./-]*\.py", q) and ".." not in q.split("/") for q in selected)
    tests = index(row["tested"], lambda t: t["variant"])
    signatures = {v["variant"] for v in row["members"] if v["variant"]}
    assert signatures == tests.keys() and all(SHA.fullmatch(h) for h in signatures)
    runs = {}
    for sig, record in tests.items():
        observed = []
        for attempt in record["runs"]:
            err = attempt.get("error", "")
            assert (err == "no_file") == (not available)
            if err:
                assert err in {"no_file", "collection", "timeout", "unavailable"}
            else:
                assert attempt["exit"] in (0, 1)
            observed.append(
                dict(states=symbols(attempt, len(names)), exit=attempt.get("exit"), error=err)
            )
        assert len(observed) == 2
        runs[sig] = observed
    assert all(
        any(x["states"][j] != "-" for g in runs.values() for x in g) for j in range(len(names))
    )
    return runs


def passing(group):
    return {i for i, v in enumerate(zip(*(r["states"] for r in group))) if v == ("p", "p")}


def evaluation(runs, ref, complete):
    base = passing(runs[EMPTY])
    overlap = len(base & passing(runs[ref]))
    obs = {k: reading(v, base) for k, v in runs.items()}
    initial = bool(base and obs[EMPTY]["clean"])
    available = bool(initial and overlap and obs[ref]["clean"])
    return dict(
        opened=int(initial),
        available=int(available),
        strict=int(available and complete),
        tested=len(base),
        same=overlap,
        reference=obs[ref]["earlier"],
        opening=obs[EMPTY]["earlier"],
    ), obs


def linked(panel):
    historical = index(records("after-frame"), lambda r: r["id"])
    connections = {
        t["id"]: t["variant"] for t in records("after-inputs") if t["panel"] == "reference"
    }
    known = {(t["id"], t["arm"]): t for t in records("after-inputs") if t["panel"] == "triage"}
    frame = index(rows("thread-effects"), lambda r: r["id"])
    controls = {
        t["id"]: t for t in rows("choices-reference") if t["tree"] == "accepted" and t["probe"]
    }
    choices = {
        (t["id"], t["side"]): t
        for t in rows("choices-study")
        if t["id"] in controls and t["side"] in ARMS
    }
    assert len(choices) == 72
    grades = index(rows(panel + "-repairs"), lambda t: (t["id"], t["arm"]))
    changed = index(
        [v for v in records("triage-tests") if v["variation"] != "inspect" and panel == "triage"],
        lambda t: (t["id"], t["side"], t["variation"]),
    )
    roster = index(records("opening-" + panel), lambda t: t["id"])
    assert len(roster) == 114 and roster.keys() == frame.keys()
    assigned, details, receipts = {}, {}, {}
    signatures = {}
    for k, row in roster.items():
        t = historical[k]
        assert row["base"] == t["base"] and row["environment"] == t["environment"]
        members = index(row["members"], lambda x: (x["role"], x["arm"], x["label"]))
        assert members.pop(("opening", "", "")) == dict(
            role="opening", arm="", label="", patch="", variant=EMPTY
        )
        ref = members.pop(("reference", "", ""))
        assert ref["patch"] == t["forward"]
        prior = ref["variant"]
        assert prior != EMPTY and (k not in connections or prior == connections[k])
        focal = controls.get(k)
        if focal:
            assert focal["variant"] == prior
        runs = rebuild(row)
        for sig, values in runs.items():
            multiset = tuple(
                (
                    q["exit"],
                    q["error"],
                    tuple((h, v) for h, v in zip(row["selectors"], q["states"]) if v != "-"),
                )
                for q in values
            )
            receipts[k, sig] = multiset
        complete = row["selected"] == row["available"]
        state, tests = evaluation(runs, prior, complete)
        info = dict(
            number=int(frame[k]["number"]),
            id=k,
            focal=int(bool(focal)),
            panel=panel,
            files=len(row["selected"]),
            found=len(row["available"]),
            **state,
        )
        details[k] = info
        for (role, arm, change), v in members.items():
            assert arm in ARMS
            patch, sig = v["patch"], v["variant"]
            decision = ""
            if role == "diagnostic":
                assert panel == "triage" and change
                d = changed.pop((k, arm, change))
                assert patch == d["variant"] and len(d["tests"]) == 2
                first, second = (x["resolved"] for x in d["tests"])
                if d["focus"]:
                    assert sig == d["focus"]["variant"]
                    decision = int(d["focus"]["trial1"] == d["focus"]["trial2"] == "pass")
            else:
                assert role == panel and not change
                r = grades.pop((k, arm))
                assert patch == r["patch"] and bool(patch) == bool(sig)
                first, second = int(r["resolved"]), int(r["second"] or 0)
                if panel == "triage":
                    if (k, arm) in known:
                        assert known[k, arm]["variant"] == sig
                    if focal:
                        z = choices[k, arm]
                        assert z["variant"] == sig and z["patch"] == patch
                        decision = int(z["trial1"] == z["trial2"] == "pass")
                else:
                    assert sig == patch
                    if focal:
                        decision = int(r["focused1"] == r["focused2"] == "pass")
            assert bool(focal) == (decision != "")
            if patch:
                assert SHA.fullmatch(patch)
                assert signatures.setdefault((k, patch), sig) == sig
                score = tests[sig]
            else:
                assert not (first or second)
                score = dict(earlier="absent")
            marker = label(k, focal["selector"]) if focal else None
            named = ""
            if marker and marker in row["selectors"] and sig:
                j = row["selectors"].index(marker)
                named = "".join(v["states"][j] for v in runs[sig])
            assigned[k, arm, change] = dict(
                **info,
                arm=arm,
                change=change,
                patch=patch,
                variant=sig,
                reuse=0,
                resolved=first,
                second=second,
                choice=decision,
                original_name=named,
                **score,
            )
    assert not grades and not changed
    if panel == "ticket":
        expected = {(r["id"], r["arm"]): r for r in rows("tickets-sessions")}
        for (k, arm), v in expected.items():
            if v["reuse"]:
                assert arm == "summary" and v["reuse"] == "archive"
                source = assigned[k, "archive", ""]
                assert (k, arm, "") not in assigned
                assigned[k, arm, ""] = dict(source, arm=arm, reuse=1)
        assert set(assigned) == {(k, a, "") for k, a in expected}
    else:
        assert len(assigned) == 342 + 23
    return details, assigned, receipts
