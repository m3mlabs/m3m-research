"""Verify the operational address code against retaken side-level receipts."""

import argparse
import json
from collections import Counter, defaultdict

from threads import P, check, read, rows

RULES = ("first", "wider")
ROUTES = ("read", "lookup", "full", "startup")
LOST = {"broken", "ambiguous", "missing", "unreadable", "unsupported"}


def classify(sides):
    assert 1 <= len(sides) <= 8 and set(sides) <= LOST | {
        "resolved",
        "resolved+",
        "moved",
        "moved+",
    }
    nmove = sides.count("moved") + sides.count("moved+")
    gaps = sum(s in LOST for s in sides)
    assert nmove + gaps == sum(not s.startswith("resolved") for s in sides)
    drift = sides.count("resolved+") + sides.count("moved+")
    kind = "mixed" if nmove and gaps else "absent" if gaps else "moved" if nmove else "direct"
    return dict(
        kind=kind,
        unchanged=not (gaps or drift),
        total=len(sides),
        drift=drift,
        unresolved=gaps + nmove,
    )


def statistic(arr):
    states = Counter(s for row in arr for s in row)
    types = Counter(classify(s)["kind"] for s in arr)
    return dict(
        n=len(arr),
        sides=states,
        groups=types,
        locate_failed=types["mixed"] + types["absent"],
        displaced=types["mixed"] + types["moved"],
        unsettled=len(arr) - types["direct"],
        same=sum(classify(s)["unchanged"] for s in arr),
    )


def tables(report):
    return {k: statistic(v) for k, v in report.items()}


def casemap(name):
    cases = {r["project"]: r["rows"] for r in rows("address-" + name)}
    assert len(cases) == 51
    return cases


def opening(views, raw, mode):
    labels = {
        (r["id"], r["earlier"]): r["assessment"]
        for r in read("path-review")
        if r["regional"] == "1"
    }
    assert len(labels) == 497
    by_task = {}
    metrics = defaultdict(list)
    totals = Counter()
    gaps = []
    observed = Counter()
    for p in views:
        name = p["project"]
        database = {w["slot"]: w["id"] for w in p["writers"]}
        results = raw[name]
        assert len(results) == len(p["readers"])
        for prior, r in zip(p["readers"], results):
            task = r["id"]
            assert task == prior["id"] and task not in by_task
            by_task[task] = r
            for policy in RULES:
                v = r[policy]
                original = prior[policy]
                states = v["states"]
                assert (
                    states.keys() == original["status"].keys() and states.keys() <= database.keys()
                )
                assert len(v["probes"]) == len(original["probes"]) == len(prior["cells"])
                report = Counter()
                assert sum(classify(s)["unresolved"] for s in states.values()) == v["count"]
                totals[policy + "_unsettled_jobs"] += bool(v["count"])
                for uid, st in states.items():
                    adj = classify(st)
                    report[adj["kind"]] += 1
                    metrics[policy].append(st)
                    prev = original["status"][uid]
                    assert adj["total"] == prev["total"]
                    if {k: adj[k] for k in prev} != prev:
                        gaps.append([task, policy, uid, "state"])
                    if policy == "wider" and (task, database[uid]) in labels:
                        metrics["path"].append(st)
                        metrics["path_" + labels[task, database[uid]]].append(st)
                        observed[task, database[uid]] += 1
                for field in ("moved", "absent", "mixed"):
                    totals[policy + "_" + field + "_jobs"] += bool(report[field])
                totals[policy + "_absent_or_mixed_jobs"] += bool(report["mixed"] + report["absent"])
                totals[policy + "_located_move_only_jobs"] += bool(
                    report["moved"] and not report["mixed"] and not report["absent"]
                )
                for route in ROUTES:
                    found = set()
                    for item in v["probes"]:
                        assert set(item[route]) <= states.keys()
                        found.update(item[route])
                    metrics[policy + "_" + route].extend(states[u] for u in found)
                    totals[policy + "_" + route + "_jobs"] += bool(found)
                for i, (a, b) in enumerate(zip(original["probes"], v["probes"])):
                    assert a.keys() == b.keys()
                    for k in sorted(a):
                        if a[k] != b[k]:
                            gaps.append([task, policy, i, k, a[k], b[k]])
    if len(views) == 51:
        assert len(by_task) == 952 and observed == Counter(labels.keys())
    if mode == "sparse" and gaps:
        print("Reproduction differences", len(gaps), gaps[:2])
    return dict(metrics=tables(metrics), jobs=totals, differences=gaps), by_task


def contrast(before, after):
    assert before.keys() == after.keys()
    comparison = {}
    for policy in RULES:
        measures = Counter()
        transitions = Counter()
        detail = []
        for key in sorted(before):
            a, b = before[key][policy], after[key][policy]
            for uid, first in a["states"].items():
                last = b["states"][uid]
                if last != first:
                    detail.append([key, uid, first, last])
                    for o, n in zip(first, last):
                        if o != n:
                            transitions[o + " to " + n] += 1
            for route in ROUTES:

                def recovered(x):
                    return {u for item in x["probes"] for u in item[route]}

                old_set, new_set = recovered(a), recovered(b)
                measures[route + "_same"] += len(old_set & new_set)
                measures[route + "_lost"] += len(old_set - new_set)
                measures[route + "_added"] += len(new_set - old_set)
                measures[route + "_tasks"] += int(old_set != new_set)
                for old, new in zip(a["probes"], b["probes"]):
                    measures[route + "_regions"] += int(old[route] != new[route])
        comparison[policy] = dict(measures=measures, transitions=transitions, changed=detail)
    return comparison


def isolated(raw, sparse):
    scope = {(r["id"], r["slot"]): r["states"] for project in raw.values() for r in project}
    assert len(scope) == sum(map(len, raw.values())) == 922
    same = defaultdict(list)
    seen = set()
    details = []
    for r in rows("scope"):
        if r["policy"] != "wider":
            continue
        k = (r["id"], r["slot"])
        value = scope[k]
        seen.add(k)
        summary = classify(value)
        assert all(summary[f] == v for f, v in r["status"].items())
        if sparse[k[0]]["wider"]["states"][k[1]] != value:
            details.append([*k, r["index"]])
        same["all"].append(value)
        if r["checks"][0]["read"]:
            same["automatic"].append(value)
    assert seen == scope.keys() and len(same["all"]) == 955
    return dict(metrics=tables(same), state_differences=details)


def integration(views, raw):
    misses = {
        (r["id"], r["earlier"])
        for r in read("attribution-pairs")
        if r["original"] == r["raised"] == "1" and r["git10"] == "0"
    }
    assert len(misses) == 11
    writers = {w["slot"]: w["id"] for v in views for w in v["writers"]}
    orig = {r["id"]: r for v in rows("changes") for r in v["changes"]}
    labels = {(r["id"], r["earlier"]): r for r in read("changes-cases")}
    totals = defaultdict(list)
    assert sum(len(v) for v in raw.values()) == len(orig) == 952
    for group in raw.values():
        for job in group:
            task = job["id"]
            ref = orig.pop(task)
            if ref["tree"] != "checked":
                assert set(job) == {"id"}
                continue
            assert ref["pending"] == job["pending"]
            assert (
                ref["confirmed"] == job["summary"]
                and job["states"].keys() == ref["confirmed"].keys()
            )
            for uid, s in job["states"].items():
                r = classify(s)
                m = job["summary"][uid]
                assert m["raised"] and all(
                    m[k] == r[k] for k in ["unchanged", "total", "unresolved"]
                )
                z = labels[task, writers[uid]]
                totals["all"].append(s)
                totals["repeated" if uid in ref["pending"] else "fresh"].append(s)
                totals["same" if r["unchanged"] else "other"].append(s)
                totals[z["assessment"]].append(s)
                if (task, writers[uid]) in misses:
                    assert z["assessment"] == "revise"
                    misses.remove((task, writers[uid]))
                    totals["extra"].append(s)
    assert not orig and not misses and len(totals["all"]) == 1406
    return tables(totals)


def verify_case(label, num):
    d = json.loads((P / f"address-case-{label}-{num}.json").read_text())
    prior = json.loads((P / f"projected-{label}-review.json").read_text())["differences"]
    name = d["project"]
    source = d["source"]
    assert d["review"] == num
    old = next(row for row in prior[name] if row[:3] == [num, "alerts", source])
    schedule = {
        r["pos"]: r
        for p in rows(f"projected-{label}-screen")
        if p["project"] == name
        for r in p["rows"]
    }
    full, reduced, extra = [d["views"][k] for k in ("full", "projected", "extend")]
    assert full[0]["registration"] == reduced[0]["registration"] == extra[0]["registration"]
    for i, step in enumerate([source, num - 1, num]):
        base = schedule[step]
        assert base["tree"] == base["original"] == "checked"
        assert reduced[i]["signature"] == base["signature"]
        assert extra[i]["paths"] == base["present"] + (len(d["add"]) if i else 0)
        for view in full, reduced, extra:
            assert view[i]["head"] == base["head"] and view[i]["pos"] == step
        if i:
            for view in (full, reduced, extra):
                assert view[i]["returned"]
            assert full[i]["sides"] == extra[i]["sides"]
            for a, b in zip(full[i]["sides"], reduced[i]["sides"]):
                if a != b:
                    assert a["resolution"] == "moved" and a["found"] in d["add"]
                    assert b["resolution"] == "missing" and b["path"] == a["path"]
            assert [s["found"] for s in full[i]["sides"] if s["found"] in d["add"]] == d["add"]
    for view, reference in [(full, old[3]), (reduced, old[4]), (extra, old[3])]:
        s = view[2]["sides"]
        assert all(not q["drifted"] for q in s)
        x = classify([q["resolution"] for q in s])
        assert view[2]["unchanged"] == x["unchanged"]
        assert reference == dict(
            pos=source,
            raised=view[2]["raised"],
            unchanged=x["unchanged"],
            unresolved=x["unresolved"],
            total=x["total"],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    verify_case("citation", 4380)
    views = rows("accumulation")
    sparse, base = opening(views, casemap("sparse"), "sparse")
    full, added = opening(views, casemap("full"), "full")
    detail = dict(
        sparse=sparse,
        full=full,
        contrast=contrast(base, added),
        review=integration(views, casemap("review")),
        single=isolated(casemap("single"), base),
    )
    check("address-results.json", json.dumps(detail, sort_keys=True, indent=2) + "\n", a.write)
    print(
        "Sparse discrepancies",
        len(sparse["differences"]),
        "full differences",
        len(full["differences"]),
    )
    for policy in RULES:
        print(policy, detail["contrast"][policy]["measures"])
    print(detail["review"]["all"], detail["single"]["metrics"]["all"])
