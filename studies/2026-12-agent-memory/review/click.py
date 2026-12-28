"""Reconstruct the pilot comparisons and the Click follow-up from published observations."""

import collections
import csv
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def read(path):
    with (BASE / (path + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def earlier():
    cases = read("results/forward-paired")
    first = [
        r for r in cases if r["repeat"] == "0" and r["control"] == "False" and r["arm"] == "asked"
    ]
    assert len(first) == 22 and len({r["case"] for r in first}) == 11
    gains, losses = [
        sum(r["baseline_pass"] == str(b) and r["pass_with"] == str(not b) for r in first)
        for b in (False, True)
    ]
    asked = [r for r in read("results/forward-writers") if r["arm"] == "asked"]
    usual = [r for r in read("results/forward-writers") if r["arm"] == "usual"]
    assert len(usual) == len(asked) == 36
    invited = {
        (r["model"], r["case"]): int(int(r["statements"]) > 0)
        for r in read("results/forward-crossed")
    }
    assert len(invited) == 72 and all(
        invited[r["model"], r["case"]] == int(int(r["statements"]) > 0) for r in asked
    )
    out = dict(
        earlier_pass=sum(r["baseline_pass"] == "True" for r in first),
        after_pass=sum(r["pass_with"] == "True" for r in first),
        gains=gains,
        losses=losses,
        usual=sum(int(r["statements"]) > 0 for r in usual),
        invited=sum(int(r["statements"]) > 0 for r in asked),
        **{who: sum(x for (k, _), x in invited.items() if k == who) for who in ("sol", "sonnet")},
    )
    checks = json.loads((BASE / "results/forward-mechanism.json").read_text())["submissions"]
    suite = json.loads((BASE / "results/forward-shipped.json").read_text())["20"]["proposals"]
    extended = [r for r in read("results/forward-extended") if r["case"] == "20"]
    wording = read("results/forward-wording")
    assert len(extended) == 12 and len(wording) == 18
    assert len({r["id"] for r in extended + wording}) == 30
    for r in extended + wording:
        key = r["id"]
        a, b = (checks[key][k] for k in ("submitted", "toggled"))
        assert a["nested"] and b["nested"] and a["chained"] != b["chained"]
        assert str(a["chained"]) == r["ok"]
        assert suite[key]["exit"] == 0 and suite[key]["summary"] == "47 passed"
    for r in wording:
        assert int(r["both_branches"]) < int(r["first_edit"])
        assert int(r["before"]) == (r["arm"] != "omit")

    def by_arm(group):
        return {
            arm: dict(n=len(rs), chained=sum(r["ok"] == "True" for r in rs))
            for arm in sorted({r["arm"] for r in group})
            if (rs := [r for r in group if r["arm"] == arm])
        }

    return out | dict(extended=by_arm(extended), wording=by_arm(wording))


def validation():
    checks = {}
    path = BASE / "paper/click-checks.jsonl"
    for z in map(json.loads, path.read_text().splitlines()):
        assert z["key"] not in checks
        assert len(z["data"]) == len(z["hashes"]) == 2
        for obs, h in zip(z["data"], z["hashes"]):
            canon = json.dumps(obs, sort_keys=True, separators=(",", ":")).encode()
            assert hashlib.sha256(canon).hexdigest() == h
            assert obs["mode"] + "-" + obs["basis"] == z["key"]
        checks[z["key"]] = z["data"]
    tests = read("paper/click-tests")
    links = read("paper/click-links")
    assert len(links) == 246 and len(tests) == 492
    index = {(r["rev"], r["mode"]): r for r in tests}
    events = []
    used = set()
    for step, view in enumerate(links):
        assert step == int(view["step"])
        status = []
        for mode in ("original", "swap"):
            test = index.pop((view["rev"], mode))
            assert all(test[k] == view[k] for k in ["source", "first", "line", "at", "step"])
            key = mode + "-" + test["basis"]
            used.add(key)
            a, b = checks[key]
            if a != b:
                assert test["status"] == "unstable"
                continue
            if test["status"] != "ok":
                assert "error" in a["probe"] or a["tests"].get("exit") not in (0, 1)
                continue
            assert all(int(test[k]) == n for k, n in a["probe"].items())
            values = a["tests"]["outcomes"]
            for k in ["passed", "failed"]:
                assert int(test[k]) == sum(x == k for x in values.values())
            status.append((a["probe"], values))
        if len(status) != 2:
            events.append(view | dict(stable=0))
            continue
        (a, pre), (b, post) = status
        lost = [k for k, v in pre.items() if v == "passed" and post.get(k) == "failed"]
        events.append(
            view
            | dict(
                stable=1,
                chained=int(a["chained"]),
                alt=int(b["chained"]),
                nested=int(a["nested"]),
                cleanup=int(a["cleanup"]),
                lost=len(lost),
                changed=int(pre != post),
                missing=len(pre.keys() - post.keys()),
                n=len(pre),
                passed=sum(v == "passed" for v in pre.values()),
                failures=sum(v == "failed" for v in pre.values()),
            )
        )
    assert not index and checks.keys() == used
    return events, len(used)


def trace_check():
    def lines(name):
        return [
            json.loads(r) for r in (BASE / f"paper/click-{name}.jsonl").read_text().splitlines()
        ]

    log = lines("context")
    unique = {}
    for event in log:
        k = event["step"], event["mode"], event["index"]
        plain = event["plain"]
        actual = event["logged"]
        assert actual["answer"] == plain["answer"] and not actual["error"] and not plain["error"]
        if event["trial"] == 0:
            assert k not in unique
            unique[k] = actual
        else:
            assert actual == unique[k] and event["trial"] == 1
        expected = ["one", "two"] + (["three"] if event["index"] == 2 else [])
        if event["mode"] == "swap":
            expected = ["one"] if event["step"] == 243 else [s for s in expected for _ in range(2)]
        assert actual["opened"] == ["root"] + expected and actual["closed"] == expected + ["root"]
        assert actual["correct"] == (event["mode"] == "original" or event["step"] >= 244)
    assert len(unique) == 18 and len(log) == 36
    for tier in ["proposed", "confirmed"]:
        body = lines(tier + "-read")
        flags = lines("confirmed" if tier == "confirmed" else "upkeep")
        assert len(body) == len(flags) == 7
        for i in range(7):
            view, flag = body[i], flags[i]
            assert view["step"] == flag["step"] and view["updated"] == flag["updated"] == (i == 6)
            stale = not view["updated"] and view["step"] >= 39
            assert view["startup_drift"] == (tier == "confirmed" and stale)
            assert view["explicit_drift"] == stale
            assert flag["literal"] and flag["rc"] == [0, 0]
            assert flag["contains_old"] == (["read", "explicit"] if i < 6 else [])
            assert flag["contains_new"] == ([] if i < 6 else ["read", "explicit"])
            assert "drift" not in view["automatic"].lower()
            assert ("(confirmed)" in view["automatic"]) == (tier == "confirmed" and i < 6)
    print("Validated 36 instrumented completions and 14 surface checks")


def main():
    trace_check()
    print("Pilot", earlier())
    events, n = validation()
    print("Unique input and condition pairs", n)
    print(
        "Path changes",
        collections.Counter(
            (r["first"], r.get("chained"), r.get("alt"), r.get("changed")) for r in events
        ),
    )
    keys = [
        "first",
        "chained",
        "alt",
        "nested",
        "cleanup",
        "lost",
        "changed",
        "missing",
        "failures",
        "drift",
        "resolved",
        "read",
        "lookup",
    ]
    last = None
    for r in events:
        current = [r.get(k) for k in keys]
        if current != last:
            print(
                r["step"],
                r["rev"][:10],
                dict(zip(keys, current))
                if last is None
                else {k: v for k, v, old in zip(keys, current, last) if v != old},
            )
            last = current


if __name__ == "__main__":
    main()
