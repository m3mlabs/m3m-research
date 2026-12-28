"""Check write and review chronology, background traffic and the shared pointer controls."""

import argparse
import json
from bisect import bisect_left
from collections import Counter

if __package__:
    from .advance import read, verified
    from .advance_frame import frame, projects
    from .advance_ranks import insufficient
    from .citation_history import read as earlier
    from .citation_store import screen, stored
else:
    from advance import read, verified
    from advance_frame import frame, projects
    from advance_ranks import insufficient
    from citation_history import read as earlier
    from citation_store import screen, stored


def sources(data):
    all_pairs = {(r["project"], r["pos"]) for r in data[-1]}
    week = {(r["project"], r["pos"]) for r in data[1]}
    sample = {}
    for row, d, _ in verified():
        name = row["project"]
        for i in d["traffic"]:
            key = name, i
            sample[key] = dict(
                project=name,
                pos=i,
                later=row["events"][i][0],
                lagged=int(key in week),
                cited=int(key in all_pairs),
            )
    assert len(sample) == 1520
    return sample


def totals(cal, sites, jobs):
    counts = Counter(e["tree"] for e in jobs.values())
    assert not cal["traffic"]
    for i in cal["sources"]:
        t = jobs[i]
        spans = t.get("spans", [])
        counts.update(
            offered=1,
            safe=int(t["tree"] == "checked"),
            proposed=int(bool(spans)),
            selection=len(spans),
            omitted=len(t.get("omit", [])),
            limited=insufficient(sites[i]),
            capped=int(t.get("blocks", 0) > 8),
        )
    for i in cal["reviews"]:
        ready = jobs[i]["tree"] == jobs[i - 1]["tree"] == "checked"
        counts.update(reviews=1, available=int(ready))
    return counts


def difference(old, new):
    saved = set()
    counts = Counter()
    conflicts = []
    for i in sorted(set(old) & set(new)):
        left, right = old[i], new[i]
        if "alerts" in left and "alerts" in right:
            counts["paired_reviews"] += 1
            counts["comparisons"] += len(saved)
            for k in ("alerts", "pending"):

                def members(e):
                    v = e[k] if k == "pending" else [a["pos"] for a in e[k]]
                    return saved.intersection(v)

                a, b = members(left), members(right)
                counts["same_" + k] += len(a & b)
                for j in sorted(a ^ b):
                    conflicts.append([i, k, j, "first" if j in a else "second"])
        if "entry" in left and "entry" in right:
            counts["paired_attempts"] += 1
            a, b = left["entry"], right["entry"]
            if a != b:
                conflicts.append([i, "placement", a, b])
            if a["written"] and b["written"]:
                saved.add(i)
    counts["paired_saves"] = len(saved)
    counts["disagreements"] = len(conflicts)
    return counts, conflicts


def verify(data, summary, preflight=False):
    inventory = iter(read("screen"))
    if not preflight:
        original = {r["project"]: {v["pos"]: v for v in r["rows"]} for r in earlier("review")}
        results = iter(read("review"))
    for cal, sites, revs in projects(data):
        name = cal["project"]
        if preflight:
            summary[name] = totals(cal, sites, screen(cal, sites, revs, next(inventory)))
            continue
        run = next(results)
        jobs, saved, paths, triggers = stored(cal, sites, revs, next(inventory), run)
        counts = totals(cal, sites, jobs)
        values = {v["pos"]: v for v in run["rows"]}
        check, issues = difference(original.get(name, {}), values)
        counts.update(check)
        counts.update(
            saved=len(saved),
            spans=sum(len(r["registered"]) for r in saved.values()),
            oversize=sum("first_oversize" in v.get("entry", {}) for v in values.values()),
            rescued=sum("retry" in r for r in saved.values()),
            reviewed=sum("alerts" in r for r in triggers.values()),
        )
        assert counts["available"] == counts["reviewed"] and counts["saved"] <= counts["proposed"]
        summary[name] = counts
        limited = sorted(
            j for j in cal["sources"] if jobs[j]["tree"] != "checked" or insufficient(sites[j])
        )
        yield name, jobs, saved, paths, triggers, limited, issues
    assert not list(inventory)
    if not preflight:
        assert not list(results)


def flags(t):
    active = {v["pos"] for v in t.get("alerts", [])}
    pending = set(t.get("pending", []))
    return dict(raised=active, pending=pending, fresh=active - pending, repeat=active & pending)


def cost(t, limited):
    row = dict(
        checked=int("alerts" in t), prior=t["available"], limited=bisect_left(limited, t["pos"])
    )
    for k, seen in flags(t).items():
        row[k] = len(seen)
    return row


def report(rows):
    a = {}
    for group, condition in (
        ("all", lambda r: True),
        ("lagged", lambda r: r["lagged"]),
        ("no_week", lambda r: not r["lagged"]),
        ("no_match", lambda r: not r["cited"]),
        ("complete", lambda r: r["checked"] and not r["limited"]),
    ):
        subset = [r for r in rows if condition(r)]
        summary = dict(
            n=len(subset),
            projects=len({r["project"] for r in subset}),
            checked=sum(r["checked"] for r in subset),
            previous=sum(r["prior"] for r in subset),
        )
        for k in ("raised", "pending", "fresh", "repeat"):
            n = [r[k] for r in subset]
            summary[k] = dict(
                total=sum(n),
                any=sum(bool(y) for y in n),
                above5=sum(y > 5 for y in n),
                largest=max(n, default=0),
            )
        a[group] = summary
    return a


def compile_rows(data, preflight):
    pool = sources(data)
    status, conflicts, traffic = {}, {}, []
    for name, jobs, paid, paths, triggers, limited, issues in verify(data, status, preflight):
        if issues:
            conflicts[name] = issues
        for i, t in triggers.items():
            if (name, i) in pool:
                traffic.append(dict(**pool.pop((name, i)), **cost(t, limited)))
    total = sum(status.values(), Counter())
    assert len(status) == 67 and total["offered"] == 5032 and total["reviews"] == 2908
    result = dict(total=total, projects=status)
    if not preflight:
        for (name, i), r in pool.items():
            assert i == 0
            traffic.append(dict(**r, **cost(dict(pos=0, available=0), [])))
        assert len(traffic) == 1520
        result.update(conflicts=conflicts, traffic=report(traffic))
    return result, traffic


def test():
    rows = {1: dict(entry=dict(written=True)), 2: dict(alerts=[dict(pos=1)], pending=[])}
    paired, changes = difference(rows, rows)
    assert not changes and paired["same_alerts"] == paired["comparisons"] == 1
    other = {1: rows[1], 2: dict(alerts=[], pending=[1])}
    assert difference(rows, other)[1] == [[2, "alerts", 1, "first"], [2, "pending", 1, "second"]]
    row = dict(pos=3, alerts=[dict(pos=0), dict(pos=1)], pending=[1, 2], available=3)
    assert cost(row, [1, 3]) == dict(
        checked=1, prior=3, limited=1, raised=2, pending=2, fresh=1, repeat=1
    )


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--screen", action="store_true")
    args = p.parse_args()
    test()
    results, traffic = compile_rows(frame(), args.screen)
    if traffic:
        emit_table("advance-traffic", traffic, args.write)
    k = "advance-trees.json" if args.screen else "advance-store.json"
    check(k, json.dumps(results, indent=2, sort_keys=True) + "\n", args.write)
    print(results["total"])
    if traffic:
        print(results["traffic"]["no_week"])
