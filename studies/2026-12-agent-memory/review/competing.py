"""Reconstruct single-record comparisons and rank changes at the reviewed revision."""

import argparse
import json
import re
from collections import Counter

from address_results import classify
from specification import digest
from threads import check
from verify import load, records, rows

HEX = re.compile(r"[a-f0-9]{64}")


def table(which):
    return {(r["project"], item["pos"]): item for r in records(which) for item in r["rows"]}


def assessment(x, old):
    if not x["returned"]:
        assert not {"sides", "raised", "unchanged"}.intersection(x)
        return None
    assert x["raised"]
    t = classify([s["resolution"] + ("+" if s["drifted"] else "") for s in x["sides"]])
    assert x["unchanged"] == t["unchanged"]
    return dict(
        pos=old, raised=True, unchanged=x["unchanged"], total=t["total"], unresolved=t["unresolved"]
    )


def snapshot(trace, name, source, target, screen, entry, prior, primary=True):
    assert len(trace) == 3 and trace[0]["registration"] == entry
    assert entry["written"]
    for j, step in enumerate([source, target - 1, target]):
        meta = screen[name, step]
        x = trace[j]
        assert meta["tree"] == "checked" and x["pos"] == step and x["head"] == meta["head"]
        if primary:
            assert x["signature"] == meta["signature"] and x["paths"] == meta["present"]
        if not j:
            continue
        assert len(x["committed"]) == len(x["visible"]) == len(entry["registered"])
        assert x["returned"] == ("sides" in x)
        if x["returned"]:
            assert x["sides"] == x["visible"]
        if j == 1:
            assert x["returned"] == prior
        else:
            assert meta["parent"] == trace[1]["head"]
    return assessment(trace[2], source)


def result():
    whole = table("advance-review")
    partial = table("projected-advance-review")
    screen = table("projected-advance-screen")
    positions = {
        (r["project"], int(r["pos"]), int(r["old_pos"])): r for r in rows("projected-advance-ranks")
    }
    original = load("projected-advance-review")
    diff = {
        (name, pos, source): (a, b)
        for name, items in original["differences"].items()
        for pos, what, source, a, b in items
        if what == "alerts"
    }
    extra = {(r["project"], r["review"], r["source"]): r["result"] for r in records("competing")}
    assert len(diff) == 28 and len(extra) == 13
    count = Counter(
        reviews=len({k[:2] for k in diff}),
        sources=len({(k[0], k[2]) for k in diff}),
        projects=len(original["differences"]),
    )
    changes = Counter()
    for item in records("projected-moves"):
        n, i, j = key = item["project"], item["review"], item["source"]
        assert key not in positions
        a, b = diff.pop(key)
        change = "lost" if not b else "added" if not a else "content"
        count[change] += 1
        f, p, e = (item[k] for k in ("full", "projected", "extend"))
        for z in (i - 1, i, j):
            assert screen[n, z]["original"] == "checked"
        for view, old, obs in [(f, whole, a), (p, partial, b)]:
            t = old[n, i]
            assert j in t["pending"]
            assert next((r for r in t["alerts"] if r["pos"] == j), None) == obs
            assert snapshot(view, n, j, i, screen, old[n, j]["entry"], True, view == p) == obs
        assert f[0]["registration"] == p[0]["registration"]
        assert (f[2]["returned"] != p[2]["returned"]) == (change != "content")
        if change == "content":
            assert a["unchanged"] and b == dict(a, unchanged=False)
        for t in (1, 2):
            assert f[t]["visible"] == f[t]["committed"] == p[t]["committed"]
            if t == 2:
                for x, y in zip(f[t]["visible"], p[t]["visible"]):
                    if x != y:
                        changes[x["resolution"] + " to " + y["resolution"]] += 1
        if e:
            count["tried"] += 1
            snapshot(e, n, j, i, screen, f[0]["registration"], True, False)
            for t in (1, 2):
                assert e[t]["committed"] == f[t]["visible"]
                assert e[t]["paths"] == p[t]["paths"] + len(item["add"][str(e[t]["pos"])])
            count["return_restored"] += int(e[2]["returned"] == f[2]["returned"])
        if e and e[2]["visible"] == f[2]["visible"]:
            count["ordinary"] += 1
            v = e
        else:
            count["expanded"] += 1
            v = extra.pop(key)
            assert snapshot(v, n, j, i, screen, f[0]["registration"], True) == a
            for t in (1, 2):
                extras = v[t]["supplement"]
                required = set(item["add"][str(v[t]["pos"])] + item["blocked"][str(v[t]["pos"])])
                provided = {q["name"] for q in extras["added"]}
                for q in extras["added"]:
                    assert re.fullmatch("[0-9a-f]{40}", q["blob"]) and 0 <= q["size"] <= 4194304
                assert required <= provided
                if t == 2 and extras["competing"]:
                    count["ambiguous"] += 1
                available = set()
                for (project, h), rr in screen.items():
                    if project == n and h <= v[t]["pos"]:
                        available.update(a[0] for a in rr.get("spans", []))
                assert not (available & provided)
                for q in extras["competing"]:
                    u = q["index"]
                    assert f[t]["visible"][u]["resolution"] == "ambiguous"
                    assert q["site"] == v[0]["registration"]["registered"][u]
                    assert HEX.fullmatch(q["key"]) and q["matches"] == sorted(set(q["matches"]))
                    assert len(q["matches"]) > 1
                    required.update(set(q["matches"]) - available)
                    if q["key"] == digest("import math"):
                        assert len(q["matches"]) == 10
                assert required == provided
        for t in (1, 2):
            assert f[t]["visible"] == v[t]["visible"] == v[t]["committed"]
        assert assessment(v[2], j) == a
    assert not diff and not extra
    hit = xarray(positions, screen, partial)
    return dict(disputes=count, states=changes, hit=hit)


def xarray(positions, screen, partial):
    name, i, j = key = "pydata/xarray", 4992, 4601
    this = positions[key]
    assert this["index"] == "637" and this["fresh"] == this["decision"] == "1"
    assert [
        k
        for k, t in positions.items()
        if t["new"] == t["decision"] == "1"
        and (0 < int(t["fresh_up"]) <= 5) != (0 < int(t["four"]) <= 5)
    ] == [key]
    assert this["four"] == "7" and this["fresh_up"] == "2"
    (hit,) = records("competing-hit")
    assert (hit["project"], hit["review"], hit["source"]) == key
    a = hit["result"]
    assert a[0]["head"] == this["earlier"] and a[2]["head"] == this["later"]
    assert all(screen[name, h]["original"] == "embedded" for h in [i, i - 1, j])
    event = partial[name, i]
    assert j not in event["pending"]
    obs = snapshot(a, name, j, i, screen, partial[name, j]["entry"], False)
    assert obs == next(q for q in event["alerts"] if q["pos"] == j)
    assert a[0]["registration"]["registered"][2] == "xarray/computation/computation.py:729-729"
    assert a[1]["visible"][2]["start"] == 794
    for r in a[1:]:
        assert r["visible"] == r["committed"]
    assert len(hit["statements"]) == 5
    for r in hit["statements"]:
        assert r["head"] in {a[1]["head"], a[2]["head"]} and 0 < r["start"] <= r["end"]
        assert HEX.fullmatch(r["file"]) and HEX.fullmatch(r["span"])
    first, second = records("duplicate-line")
    assert (
        second == dict(first, repeat=2) and first["repeat"] == 1 and first["head"] == a[2]["head"]
    )
    trials = first["trials"]
    assert len(trials) == 4
    assert trials[-1] == dict(trials[0], label="restore")
    assert trials[0]["sides"] == a[2]["visible"]
    assert trials[0]["body"] == hit["statements"][3]["file"]
    assert len({r["body"] for r in trials}) == 3
    assert len({(r["selection"], r["tree"]) for r in trials}) == 1
    out = {}
    for entry, label, expr in zip(
        trials,
        ["unchanged", "spaces", "parentheses", "restore"],
        [
            " = _get_keep_attrs(default=True)",
            "=_get_keep_attrs(default=True)",
            " = (_get_keep_attrs(default=True))",
            " = _get_keep_attrs(default=True)",
        ],
    ):
        assert entry["label"] == label and entry["spelling"] == digest(
            "        keep_attrs" + expr + "\n"
        )
        statuses = entry["sides"]
        assert len(statuses) == 8
        changed = [
            j for j, s in enumerate(statuses) if s["resolution"] != "resolved" or s["drifted"]
        ]
        assert changed == ([2] if entry["returned"] else [])
        assert statuses[2]["resolution"] == ("ambiguous" if changed else "resolved")
        assert statuses[2]["start"] == (None if changed else 789)
        out[label] = entry["returned"]
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    details = result()
    check("competing-results.json", json.dumps(details, sort_keys=True, indent=2) + "\n", a.write)
    print(details)
