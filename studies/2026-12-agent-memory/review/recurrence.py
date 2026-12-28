"""Descriptive same-history sensitivity. Repeated sessions supply no new histories."""

import argparse
import csv
import io
import json
from collections import Counter

if __package__:
    from .verify import PAPER, load, records, rows
else:
    from verify import PAPER, load, records, rows


def table(name, arm):
    items = [r for r in rows(name) if r["arm"] == arm]
    idx = {r["id"]: r for r in items}
    assert len(idx) == len(items)
    return idx


def event(h):
    return h["order"], h["step"], h["route"], h["version"], h["before"]


def early(entries, slots):
    return len({j for j, _, _, v, b in entries if j in slots and v == 1 and b})


def matches(key, arm, rows_, fields, receipt, earlier):
    exact = receipt["exact"]
    assert receipt["session"] == rows_["session_hash"]
    assert (receipt["id"], receipt["arm"]) == (key, arm)
    hits = {event(h) for h in exact}
    assert len(hits) == len(exact)
    assert all(
        1 <= h["step"] <= int(rows_["tools"])
        and h["before"] in [True, False]
        and h["order"] in range(6)
        and h["version"] in [0, 1]
        for h in exact
    )
    if arm == "linked":
        assert exact == earlier["exact"]
    seen = {
        (j, h["step"], h["route"], h["version"], h["before"])
        for j, events in enumerate(earlier["routes"])
        for h in events
        if h["route"] in {"read_hook", "search_hook", "explicit"}
    }
    # One clipped duplicate had the right approval and operative clause but
    # lacked the last sentence in full. Two earlier complete receipts survive.
    delta = seen - hits
    if key == "r087" and arm == "current":
        assert delta == {(5, 6, "explicit", 1, True)}
        assert {step for j, step, _, v, b in hits if j == 5 and b and v == 1 and step < 6} == {3, 5}
    else:
        assert not delta
    assert not hits - seen and early(hits, fields) == early(seen, fields)
    return early(hits, fields)


def aggregate(items):
    parts = ["both", "a_only", "c_only", "neither"]
    c = Counter(r["outcome"] for r in items)
    totals = {k: c[k] for k in parts}
    for panel in ["a", "c"]:
        totals[panel + "_delivered"] = sum(r[panel + "_receipt"] == 2 for r in items)
    totals["aligned"] = sum(r["aligned"] for r in items)
    totals["flips"] = c["a_only"] + c["c_only"]
    return totals


def check():
    plan = {r["id"]: r for r in load("schedule")["assignments"]}
    a = table("sessions", "current")
    archive = table("sessions", "archive")
    c = table("inline-sessions", "linked")
    comments = table("inline-sessions", "inline")
    named = table("continuity-sessions", "named")
    keys = {k for k, v in plan.items() if v["lapse"]}
    assert len(keys) == 64 and keys == c.keys() == comments.keys() == named.keys()
    assert len(plan) == 192 and plan.keys() == a.keys() == archive.keys()
    seals = {r["id"]: r for r in records("same-seals")}
    kk = {r["id"]: r for r in records("continuity")}
    saved = records("recurrence-receipts")
    scanned = {(r["id"], r["arm"]): r for r in saved}
    assert len(saved) == len(scanned) == 2 * len(keys) and len({r["plugin"] for r in saved}) == 1
    compares = {(r["id"], r["arm"]): r for p in ["delivery", "inline-delivery"] for r in records(p)}
    ans_a = table("contracts-answers", "current")
    ans_c = table("inline-answers", "linked")
    items = []
    for k in sorted(keys):
        s = seals[k]
        case = plan[k]
        fields = {j for j, v in enumerate(case["levels"]) if v == "handover"}
        assert len(fields) == 2 and a[k]["model"] == case["model"] and c[k]["model"] == "opus"
        assert a[k]["head"] != c[k]["head"] == s["heads"]["linked"]
        assert a[k]["domain"] == c[k]["domain"] == case["domain"]
        assert archive[k]["resolved"] == "0" and comments[k]["resolved"] == "1"
        sub = dict(
            id=k,
            client=case["model"],
            domain=case["domain"],
            cycle=1 + case["block"] // 3,
            a_first=int(case["arms"].index("current") < case["arms"].index("archive")),
            c_first=int(s["arms"][0] == "linked"),
            named_first=int(kk[k]["arms"][0] == "named"),
        )
        for letter, arm, tab, ans in [("a", "current", a, ans_a), ("c", "linked", c, ans_c)]:
            r = scanned[k, arm]
            assert r["prompt"] == s["prompt"] and r["reasons"] == [
                s["explanations"][i] for i in (1, -1)
            ]
            assert ans[k]["session_hash"] == tab[k]["session_hash"]
            sub[letter + "_receipt"] = matches(k, arm, tab[k], fields, r, compares[k, arm])
            sub[letter + "_pass"] = int(tab[k]["resolved"])
            sub[letter + "_ask"] = ans[k]["category"]
            sub[letter + "_error"] = tab[k]["error"]
        sub["named_pass"] = int(named[k]["resolved"])
        x, y = sub["a_pass"], sub["c_pass"]
        sub["outcome"] = ("neither", "c_only", "a_only", "both")[2 * x + y]
        sub["aligned"] = int(x != y and (sub["a_receipt"], sub["c_receipt"]) == (2 * x, 2 * y))
        items.append(sub)
    totals = {m: aggregate([r for r in items if r["client"] == m]) for m in ["astra", "opus"]}
    totals["cycles"] = []
    for i in range(4):
        row = {}
        for lapse in [False, True]:
            ids = [k for k, v in plan.items() if v["block"] // 3 == i and v["lapse"] == lapse]
            assert len(ids) == (16 if lapse else 32)
            for arm, t in [("current", a), ("archive", archive)]:
                row[arm + ("_expired" if lapse else "_kept")] = sum(
                    int(t[k]["resolved"]) for k in ids
                )
        totals["cycles"].append(row)
    totals["order"] = {}
    for side in ["a", "c", "named"]:
        groups = {}
        for first in [0, 1]:
            group = [r for r in items if r[side + "_first"] == first]
            groups["earlier" if first else "later"] = [
                sum(r[side + "_pass"] for r in group),
                len(group),
            ]
        totals["order"][side] = groups
    return items, totals


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    data, report = check()
    stream = io.StringIO()
    wr = csv.DictWriter(stream, fieldnames=list(data[0]), lineterminator="\n")
    wr.writeheader()
    wr.writerows(data)
    for file, body in [
        ("recurrence.csv", stream.getvalue()),
        ("recurrence.json", json.dumps(report, sort_keys=True, indent=2) + "\n"),
    ]:
        path = PAPER / file
        if args.write and not path.exists():
            path.write_text(body, encoding="utf-8")
        assert path.read_text(encoding="utf-8") == body
    print(report)


if __name__ == "__main__":
    main()
