"""Reconstruct the full six-project time grid and repeat allocation without running code."""

import argparse
import re
import textwrap
from collections import Counter, defaultdict

from after_frame import OBSERVED, calibration, index, schedule
from decisions import constant, digest
from verify import records, rows

REV = re.compile("[a-f0-9]{40}")


def scripts():
    _, controls, programs = calibration()
    frame, targets, links = schedule(programs, controls)
    result = {n: digest(source) for n, source in programs.items()}
    begin = constant("choice_checks.py", "START")
    end = constant("choice_checks.py", "END")
    for n, v in constant("after_diagnosis.py", "ADAPTED").items():
        result[-n] = digest(begin + textwrap.indent(v, "    ") + end)
    assert len(result) == len(set(result.values())) == 28
    assert records("sequence-programs") == [
        dict(code=n, digest=v) for n, v in sorted(result.items())
    ]
    return frame, targets, links, result


def timeline(frame, targets, links):
    window = records("sequence")
    by_head = index(window, lambda r: r["head"])
    grid = index(window, lambda r: (r["repo"], r["step"]))
    assert len(by_head) == 7205
    anchor = defaultdict(dict)
    for r in frame.values():
        for key, rev in (("start", "base"), ("end", "landing")):
            h = (r[rev], r["environment"])
            assert anchor[r["repo"]].setdefault(r[key], h) == h

    grouped = defaultdict(dict)
    for n, t in targets.items():
        grouped[t["repo"]][n] = t
    dates = {r["id"]: r for r in rows("python-survival") if r["point"] == "later"}
    assert len(grouped) == 6
    for n, t in targets.items():
        ref = dates[t["id"]]
        last = by_head[ref["checkout"]]
        assert last["repo"] == t["repo"] and n in last["active"]
        assert int(ref["intervening"]) == last["step"] - t["end"]
        assert by_head[t["landing"]]["step"] == t["end"]
    for (n, k), link in links.items():
        p = by_head[link["base"]]
        assert p["repo"] == link["repo"] and n in p["active"]
        assert p["step"] == frame[k]["start"] and p["environment"] == frame[k]["environment"]
    ordered = []
    expected = 0
    for project, cases in sorted(grouped.items()):
        a = min(t["end"] for t in cases.values())
        b = max(r["start"] for r in frame.values() if r["repo"] == project)
        for j in range(a, b + 1):
            p = grid[project, j]
            assert (
                p["tree"] == "checked" and REV.fullmatch(p["head"]) and REV.fullmatch(p["parent"])
            )
            if j > a:
                assert p["parent"] == ordered[-1]["head"]
            assert p["active"] == sorted(n for n, r in cases.items() if r["end"] <= j)
            expected += len(p["active"])
            closest = min(anchor[project], key=lambda x: (abs(x - j), x))
            assert closest == p["anchor"]
            h, env = anchor[project][closest]
            assert p["environment"] == env
            if j == closest:
                assert h == p["head"]
            ordered.append(p)
        for t in cases.values():
            assert dates[t["id"]]["checkout"] == ordered[-1]["head"]
    assert expected == 22237 and ordered == window
    return ordered


def signals(window, targets):
    locations = index(records("sequence-links"), lambda r: r["number"])
    assert locations.keys() == targets.keys()
    before = {w["id"]: w for project in records("accumulation") for w in project["writers"]}
    watch = {}
    for n, r in locations.items():
        t = targets[n]
        assert r["commit"] == t["landing"] and r["id"] == t["id"]
        short = r["commit"][:11]
        phrase = constant("accumulation.py", "PTR").format(slot=r["slot"], short=short)
        assert r["tag"] == digest(phrase)
        if t["id"] in before:
            earlier = before[t["id"]]
            assert earlier["slot"] == r["slot"]
            assert all(r[k] == v for k, v in earlier["wider"].items())
        else:
            assert r["slot"] == digest("sequence|" + t["id"])[:16]
        assert 0 <= len(r["registered"]) <= len(r["spans"]) <= 8
        assert r["written"] == bool(r["registered"])
        if r["registered"]:
            assert r["registered"] == r.get("retry", r["spans"])
        watch[n] = {v.rsplit(":", 1)[0] for v in r["registered"]}
    by_head = index(records("sequence-review"), lambda r: r["head"])
    used = set()
    out = {}
    for i, r in enumerate(window):
        if not i or r["repo"] != window[i - 1]["repo"]:
            continue
        head = r["head"]
        record = by_head[head]
        used.add(head)
        parent = window[i - 1]
        assert record["parent"] == parent["head"] and r["repo"] == record["repo"]
        active = set(parent["active"])
        monitored = {n for n in active if watch[n]}
        files = set(record["paths"])
        assert sorted(files) == record["paths"] and record["changed"] >= len(files)
        assert files <= set().union(*(set(targets[n]["files"]) | watch[n] for n in active))
        assert record["direct"] == sorted(n for n in active if files & set(targets[n]["files"]))
        assert record["linked"] == sorted(n for n in active if files & watch[n])
        alerts = index(record["alerts"], lambda a: a["number"])
        assert alerts.keys() <= monitored and set(record["pending"]) <= monitored
        for a in alerts.values():
            assert a["raised"] and isinstance(a["unchanged"], bool)
            assert 0 <= a["unresolved"] <= a["total"] and a["total"] >= 1
        for n in active:
            out[head, n] = dict(
                direct=int(n in record["direct"]),
                linked=int(n in record["linked"]),
                raised=int(n in alerts),
                changed=int(n in alerts and not alerts[n]["unchanged"]),
                new=int(n in alerts and n not in record["pending"]),
                pending=int(n in record["pending"]),
                unresolved=int(n in alerts and alerts[n]["unresolved"] > 0),
            )
    assert len(out) == 22213 and used == by_head.keys() and len(used) == 7199
    return out


def expected(window, probes):
    programs = defaultdict(list)
    for state in window:
        for n in probes:
            if abs(n) in state["active"]:
                programs[n].append(state)
    assert sum(map(len, programs.values())) == 25678
    return programs


def tested(series, probes):
    def key(r):
        return (r["head"], r["code"], tuple(r["environment"]), r["trial"])

    observed = index(records("sequence-main"), key)
    repeats = index(records("sequence-confirm"), key)
    assert len(observed) == 25678 and observed.keys().isdisjoint(repeats)
    out = {}
    for code, states in series.items():
        probe = probes[code]
        main = []
        for r in states:
            v = observed.pop((r["head"], code, tuple(r["environment"]), 1))
            assert v["program"] == probe and v["status"] in OBSERVED
            main.append(v["status"])
        for i, state in enumerate(states):
            head = state["head"]
            env = tuple(state["environment"])
            neighbor = {q for q in (i - 1, i + 1) if 0 <= q < len(states)}
            other = {tuple(states[q]["environment"]) for q in neighbor} - {env}
            check = (
                len(neighbor) < 2
                or bool(other)
                or any(main[q] != main[i] for q in neighbor)
                or int(digest(probe + "|" + head)[:8], 16) % 100 == 0
            )

            def which(e, t):
                trial = repeats.pop((head, code, e, t))
                assert trial["program"] == probe and trial["status"] in OBSERVED
                return trial["status"]

            result = dict(first=main[i], second=which(env, 2) if check else "", cross={})
            for alternate in other:
                result["cross"][alternate] = [which(alternate, t) for t in (1, 2)]
            out[head, code] = result
    assert not observed and not repeats
    return out


def verify(scope):
    frame, targets, links, probes = scripts()
    window = timeline(frame, targets, links)
    series = expected(window, probes)
    print(len(series), "programs", sum(map(len, series.values())), "primary checks")
    if scope == "plan":
        return
    queues = signals(window, targets)
    print(
        "Inspection counts",
        Counter({k: sum(x[k] for x in queues.values()) for k in next(iter(queues.values()))}),
    )
    if scope == "review":
        return
    outcomes = tested(series, probes)
    return frame, targets, series, queues, outcomes


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("scope", choices=["plan", "review", "all"])
    verify(p.parse_args().scope)
