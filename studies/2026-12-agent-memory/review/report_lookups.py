"""Check the identity of each pre-edit observation against the frozen target and operation."""

import argparse
from collections import Counter, defaultdict

if __package__:
    from .move_sample import BINARY
    from .portfolios import emit, encode
    from .prediction import csv_text
    from .renew_plan import validate
    from .upkeep_frame import P, read
else:
    from move_sample import BINARY
    from portfolios import emit, encode
    from prediction import csv_text
    from renew_plan import validate
    from upkeep_frame import P, read


def frame():
    operations = defaultdict(dict)
    for op in read(P / "renew-actions.csv"):
        if int(op["writes"]):
            operations[int(op["n"])][int(op["index"])] = (op["actual"], int(op["writes"]))
    files = {t["n"]: t for t in read(P / "renew-terms.jsonl")}
    for t, d, seq, plan, r in validate():
        versions = files[t["n"]]["events"]
        assert len(versions) == len(d["events"])
        probes = []
        changed = done = False
        for j, (v, after) in enumerate(zip(d["events"], versions), 1):
            assert v["rev"] == after["rev"] and v["old"]
            edits = v["edits"]
            size = after["lines"] - sum(m - n for _, n, _, m in edits)
            assert size >= 0
            if j > 1:
                assert size == versions[j - 2]["lines"]
            ranges = []
            for start, n, _, m in edits[:3]:
                if not size:
                    break
                line = min(size, max(1, start + int(not n)))
                pair = [max(1, line - 10), min(size, line + 10)]
                if pair not in ranges:
                    ranges.append(pair)
            op, writes = operations[t["n"]].get(j, ("", 0))
            assert not writes or (not done and j in plan)
            probes.append(
                dict(
                    index=j,
                    rev=v["prev"],
                    lines=size,
                    ranges=ranges,
                    maintained="retired" if done else "updated" if changed else "same",
                    op=op,
                    writes=writes,
                )
            )
            changed = changed or bool(writes)
            done = done or op == "retire"
        yield t, d, plan, probes, r["status"] == "confirmed"


def delivery(hits):
    for item in hits:
        if item:
            site, state, alert = item
            assert site in (0, 1) and alert in (0, 1) and isinstance(state, str) and state
    full = hits[0] if hits else []
    local = [v for v in hits[1:] if v]
    assert all(full and v[1] == full[1] for v in local)
    assert not full or full[1] in ("broken", "resolved")
    return dict(
        whole=int(bool(full)),
        whole_here=int(bool(full) and full[0]),
        single=int(len(hits) > 1 and bool(hits[1])),
        region=int(bool(local)),
        region_here=int(any(v[0] for v in local)),
        resolution=full[1] if full else "",
        drift=full[2] if full else "",
        calls=len(hits),
    )


def collect():
    runs = iter(read(P / "report-lookups.jsonl"))
    baseline = {v["n"]: {x["rev"]: x for x in v["checks"]} for v in read(P / "upkeep-drift.jsonl")}
    events = {(int(r["n"]), int(r["pos"])): r for r in read(P / "upkeep-events.csv")}
    for t, d, plan, probes, ok in frame():
        n = t["n"]
        if ok:
            run = next(runs)
            assert (run["n"], run["reason"], run["cli"]) == (n, t["reason"], BINARY)
            assert len(run["visits"]) == len(probes)
        for j, (v, p) in enumerate(zip(d["events"], probes)):
            event = events[n, v["pos"]]
            assert int(event["file"])
            out = dict(
                n=n,
                project=t["project"],
                pos=v["pos"],
                revision=v["rev"],
                index=j + 1,
                kind=event["kind"],
                action=event["action"],
                earlier=int(event["earlier"]),
                valid=int(ok),
                before_retirement=int(p["maintained"] != "retired"),
                maintained=p["maintained"],
                op=p["op"],
                prior=int(event["prior"]),
                ranges=len(p["ranges"]),
            )
            old = new = []
            if ok:
                record = run["visits"][j]
                assert all(record[k] == x for k, x in p.items())
                assert baseline[n][p["rev"]]["raised"] == out["prior"]
                old = record["base"]
                assert len(old) == 1 + len(p["ranges"])
                assert ("new" in record) == (p["maintained"] == "updated")
                if "new" in record:
                    new = record["new"]
                    assert len(new) == len(old)
                elif p["maintained"] == "same":
                    new = old
            out["probes"] = len(old) + (len(new) if p["maintained"] == "updated" else 0)
            for arm, record in [("old", old), ("new", new)]:
                out.update({arm + "_" + k: s for k, s in delivery(record).items()})
            yield out
    assert not list(runs)


def review_ranks(rows):
    ranks = read(P / "report-ranks.csv")
    paths = {(r["n"], r["revision"]): r for r in rows}
    assert len(paths) == 1928 and len(ranks) == 62
    for v in ranks:
        n = int(v["n"])
        match = paths.get((n, v["rev"]))
        assert bool(match) == (v["file"] == "True")
        if match:
            assert v["kind"] == match["kind"] and v["action"] == match["action"]
        detail = dict(
            n=n,
            project=v["project"],
            pos=int(v["pos"]),
            revision=v["rev"],
            first=int(v["first"] == "True"),
            earlier=int(v["earlier"] == "True"),
            why=int(v["why"] == "True"),
            gap=int(v["gap_why"] == "True"),
            landed=int(v["landed"] == "True"),
            path=int(bool(match)),
            registered=int(match and match["valid"] or 0),
            old_alert=match["prior"] if match else "",
            state=match["maintained"] if match else "",
            action=v["action"],
        )
        for k in ("exact", "follow", "combined", "combined_exact"):
            detail[k] = int(v[k])
        for a in ("old", "new"):
            for k in delivery([]):
                key = a + "_" + k
                detail[key] = match[key] if match else delivery([])[k]
        yield detail


ROUTES = ("whole", "whole_here", "single", "region", "region_here")


def traffic(rows):
    groups = {
        "all": rows,
        "with_activity": [r for r in rows if r["kind"]],
        "through": [r for r in rows if r["before_retirement"]],
        "no_largest": [r for r in rows if r["n"] != 1378],
    }
    results = {}
    for name, group in groups.items():
        body = dict(visits=len(group), actual_calls=sum(r["probes"] for r in group))
        for a in ("old", "new"):
            body[a] = {k: sum(r[a + "_" + k] for r in group) for k in (*ROUTES, "calls")}
            body[a]["states"] = dict(Counter(r[a + "_resolution"] for r in group))
            body[a]["regional_states"] = dict(
                Counter(r[a + "_resolution"] for r in group if r[a + "_region"])
            )
        results[name] = body
    return results


def group(rows):
    result = dict(
        events=len(rows),
        reports=len(set(r["n"] for r in rows)),
        path=sum(v["path"] for v in rows),
        registered=sum(v["registered"] for v in rows),
        after_retirement=sum(v["state"] == "retired" for v in rows),
    )
    for k in ROUTES:
        out = {}
        for a in ("old", "new"):
            returned = [r for r in rows if r[a + "_" + k]]
            gain = {
                p: [sum(not 0 < r[p] <= i for r in returned) for i in (1, 5, 20)]
                for p in ("exact", "follow", "combined", "combined_exact")
            }
            out[a] = dict(
                observed=len(returned),
                additional=gain,
                distinct=len({r["n"] for r in returned}),
                earlier_alert=sum(r["old_alert"] for r in returned),
                side_reports_drift=sum(bool(r[a + "_drift"]) for r in returned),
                states=dict(Counter(r[a + "_resolution"] for r in returned)),
                additional_at_five={
                    method: dict(
                        Counter(r[a + "_resolution"] for r in returned if not 0 < r[method] <= 5)
                    )
                    for method in ("combined", "combined_exact")
                },
            )
        out["gains"] = sum(r["new_" + k] and not r["old_" + k] for r in rows)
        out["losses"] = sum(r["old_" + k] and not r["new_" + k] for r in rows)
        result[k] = out
    return result


def analyze(write):
    visits = list(collect())
    rows = list(review_ranks(visits))
    results = dict(traffic=traffic(visits))
    for name, filter_row in {
        "all": lambda r: True,
        "first": lambda r: r["first"],
        "from_messages": lambda r: r["earlier"],
        "from_file": lambda r: not r["earlier"],
        "landed": lambda r: r["landed"],
        "why": lambda r: r["why"],
        "gap": lambda r: r["gap"],
        "through": lambda r: r["state"] != "retired",
        "retired": lambda r: r["state"] == "retired",
        "gap_first": lambda r: r["gap"] and r["first"],
    }.items():
        results[name] = group([r for r in rows if filter_row(r)])
    assert results["traffic"]["all"]["actual_calls"] == 5881
    assert results["traffic"]["all"]["old"]["regional_states"] == {"resolved": 41, "broken": 356}
    assert results["traffic"]["through"]["new"]["regional_states"] == {"resolved": 65, "broken": 42}
    emit(P / "report-traffic.csv", csv_text(visits), write)
    emit(P / "report-access.csv", csv_text(rows), write)
    emit(P / "report-access.json", encode(results), write)
    print(results["traffic"]["all"], results["all"]["region"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    analyze(p.parse_args().write)
