"""Compare the two search spaces without treating repeated calls as extra observations."""

import argparse
import json
import re
from collections import Counter

from neighbor_audit import jobs_for, previous
from neighbor_plan import ARMS, jobs, validate
from record_state import dispositions
from threads import check
from verify import records


def split(row, *remove):
    return {k: v for k, v in row.items() if k not in remove}


def entries(q):
    by_id = {}
    for where, groups in (("site", q["sites"]), ("elsewhere", [q["elsewhere"]])):
        for group in groups:
            for i, drift, outside in group:
                assert i not in by_id
                by_id[i] = [where, drift, outside]
    return by_id


def indexes():
    certificates = {}
    sides = {}
    diffs = []
    pairs = records("first-record-state"), records("record-state")
    assert len(pairs[0]) == len(pairs[1]) == 847
    for x, y in zip(*pairs):
        assert split(x, "checks") == split(y, "checks") and len(x["checks"]) == len(y["checks"])
        project = x["project"]
        for j, (a, b) in enumerate(zip(x["checks"], y["checks"])):
            assert split(a, "sides") == split(b, "sides", "tree")
            assert len(a["sides"]) == len(b["sides"])
            assert re.fullmatch("[a-f0-9]{40}", b["tree"])
            assert certificates.setdefault((project, b["at"]), b["tree"]) == b["tree"]
            if not j:
                assert split(b, "tree") == a
                continue
            k = b["id"]
            assert k not in sides
            sides[k] = [dispositions(r["sides"]) for r in (a, b)]
            for i, (u, v) in enumerate(zip(a["sides"], b["sides"])):
                assert (u["basis"], u["path"]) == (v["basis"], v["path"])
                if u != v:
                    diffs.append(
                        dict(
                            project=project,
                            id=k,
                            source=y["rev"],
                            side=i + 1,
                            former=split(u, "path", "basis"),
                            dated=split(v, "path", "basis"),
                        )
                    )
    assert len(sides) == 986
    return certificates, sides, diffs


def difference(a, b):
    if a == b:
        return ""
    if a is None:
        return "added"
    if b is None:
        return "removed"
    return "reclassified"


def compare():
    cert, sides, changes = indexes()
    plans = iter(records("neighbor-plan"))
    original = iter(records("first-neighbor-replay"))
    corrected = iter(records("neighbor-replay"))
    archive = previous()
    events = []
    calls = Counter()
    target = []
    mismatches = []
    for job in jobs():
        plan = next(plans)
        validate(plan, job)
        h, d, assignments, _, _ = job
        name = h["project"]
        for policy in ARMS:
            x, y = next(original), next(corrected)
            assert x["mode"] == y["mode"] == policy and split(x, "events") == split(y, "events")
            sx, sy = [jobs_for(plan, job, a, archive) for a in (x, y)]
            assert sx[0] == sy[0] and len(x["events"]) == len(y["events"])
            for a, b in zip(x["events"], y["events"]):
                assert split(a, "query", "extra") == split(b, "tree", "query", "extra")
                if "query" not in a:
                    assert b == a
                    continue
                uid = h["events"][a["i"]][0]
                src = assignments[a["i"]]["old"]
                parent = h["events"][a["i"] - 1][0]
                assert cert[name, parent] == b["tree"]
                for kind in ("query", "extra"):
                    assert len(a[kind]) == len(b[kind])
                    for first, last in zip(a[kind], b[kind]):
                        assert first["p"] == last["p"]
                        u, v = entries(first), entries(last)
                        calls[policy] += 1
                        for i in sorted(u.keys() | v.keys()):
                            change = difference(u.get(i), v.get(i))
                            if change:
                                events.append(
                                    dict(
                                        policy=policy,
                                        project=name,
                                        id=uid,
                                        path=first["p"],
                                        channel=kind,
                                        source=h["events"][i][0],
                                        target=i == src,
                                        original=u.get(i),
                                        dated=v.get(i),
                                        change=change,
                                    )
                                )
            assert len(sx[1]) == len(sy[1]) == len(assignments)
            for a, b in zip(sx[1], sy[1]):
                uid = a["id"]
                assert uid == b["id"]
                for n, r in enumerate((a, b)):
                    if not r["all_rank"]:
                        continue
                    measure = sides[uid][n]
                    expected = [
                        measure["changed"],
                        measure["failed"] + measure["moved"] + measure["moved_changed"],
                    ]
                    reported = [r["all_drift"], r["all_broken"]]
                    if expected != reported:
                        assert n == 0
                        mismatches.append(
                            dict(
                                project=name, id=uid, policy=policy, lookup=reported, show=expected
                            )
                        )
                fields = (
                    "all_rank",
                    "primary_rank",
                    "extra_rank",
                    "all_drift",
                    "all_broken",
                    "all_sited",
                )
                if any(a[k] != b[k] for k in fields):
                    target.append(
                        dict(
                            project=name,
                            id=uid,
                            policy=policy,
                            source=a["older"],
                            original={k: a[k] for k in fields},
                            dated={k: b[k] for k in fields},
                        )
                    )
    assert not list(plans) and not list(original) and not list(corrected)
    assert {x["id"][:8] for x in mismatches} == {"80fe2f43", "aa73c1ed", "371fcfb4"}
    labels = Counter((r["former"]["state"], r["dated"]["state"]) for r in changes)
    return dict(
        lookups=calls,
        former_mismatches=mismatches,
        dated_mismatches=0,
        changed_target_positions=target,
        changed_returns=events,
        changed_returns_by_type=Counter(r["change"] for r in events),
        changed_records=len({r["id"] for r in changes}),
        transitions={a + "/" + b: n for (a, b), n in labels.items()},
        sides=changes,
    )


def maintenance():
    out = {}
    for name, field in [
        ("upkeep-drift", "checks"),
        ("renew-operations", "history"),
        ("report-lookups", "visits"),
        ("visibility-chain", "runs"),
    ]:
        a, b = records(name), records("dated-" + name)
        assert len(a) == len(b)
        scan = dict(
            histories=len(a),
            before=sum(len(s[field]) for s in a),
            after=sum(len(s[field]) for s in b),
            different=[x.get("n", 0) for x, y in zip(a, b) if x != y],
        )
        if name == "visibility-chain":
            x, y = a[0], b[0]
            assert split(x, "runs") == split(y, "runs")
            scan["revisions"] = x["end"] - x["start"] + 1
        else:
            assert all(
                x["n"] == y["n"] and x["reason"] == y["reason"] and x["cli"] == y["cli"]
                for x, y in zip(a, b)
            )
        out[name] = scan
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--only", choices=["maintenance", "compare", "index"])
    a = p.parse_args()
    if a.only == "index":
        c, s, f = indexes()
        print(len(c), len(s), len(f))
    if a.only in (None, "maintenance"):
        stats = maintenance()
        check("index-maintenance.json", json.dumps(stats, indent=2, sort_keys=True) + "\n", a.write)
        print(stats)
    if a.only in (None, "compare"):
        report = compare()
        check("index-changes.json", json.dumps(report, indent=2, sort_keys=True) + "\n", a.write)
        print({k: (len(v) if isinstance(v, list) else v) for k, v in report.items()})
