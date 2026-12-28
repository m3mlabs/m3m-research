"""Verify isolated probes, same-file comparisons and two-record reproductions."""

import argparse
import collections
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "paper"


def read(name):
    return [json.loads(line) for line in (P / (name + ".jsonl")).read_text().splitlines()]


def verify_target(record, case, source, pos, policy):
    target = record["slot"]
    assert record["writer"] == source["commit"] and record["reader"] == case["commit"]
    if policy in ("wider", "first"):
        positions = source[policy]["registered"]
    else:
        positions = [source["wider"]["registered"][int(policy.split("_")[1])]]
    assert positions == record["registered"] and record["ok"]
    cell = case["cells"][pos]
    assert cell == record["probe"] and cell["sha"] == record["sha"]
    height = record["size"]
    width = min(cell["end"], height) + 1 - cell["start"]
    assert width > 0
    other = record["comparator"]
    assert len(record["checks"]) == 1 + int(bool(other))
    left = cell["start"] - 1
    right = height - (cell["start"] + width - 1)
    if other:
        assert other["end"] - other["start"] + 1 == width
        assert other["path"] == cell["path"] and other["sha"] == cell["sha"]
        assert other["start"] == (1 if left >= right else height + 1 - width)
        assert other["end"] < cell["start"] or other["start"] > cell["end"]
    else:
        assert max(left, right) < width
    for r in record["checks"]:
        assert all(set(r[route]) <= {target} for route in ("startup", "lookup", "read", "full"))
    u = record["checks"][0]
    return dict(
        solo=bool(u["read"]),
        lookup=bool(u["lookup"]),
        alert=bool(u["warning"]),
        prior_unresolved=case["wider"]["status"][target]["unresolved"] > 0,
        unresolved=record["status"]["unresolved"] > 0,
        matched=record["status"] == case["wider"]["status"][target],
        drift=record["status"]["drift"] > 0,
        multiple=len(positions) > 1,
        pooled=target in case["wider"]["probes"][pos]["read"],
        far=other is not None,
        far_read=bool(other and record["checks"][1]["read"]),
        far_lookup=bool(other and record["checks"][1]["lookup"]),
        far_warning=bool(other and record["checks"][1]["warning"]),
    )


def counts(items):
    return (
        dict(n=len(items), **{k: sum(bool(r[k]) for r in items) for k in sorted(items[0])})
        if items
        else {"n": 0}
    )


def table(values):
    return {
        "all": counts(values),
        "drop": counts([v for v in values if not v["solo"] and v["pooled"]]),
        "recover": counts([v for v in values if v["solo"] and not v["pooled"]]),
        "status_diff": counts([v for v in values if not v["matched"]]),
        "unsettled": counts([v for v in values if v["unresolved"]]),
        "settled": counts([v for v in values if not v["unresolved"]]),
        "distant": counts([v for v in values if v["far"]]),
        "near_read": counts([v for v in values if v["far"] and v["solo"]]),
        "near_omitted": counts([v for v in values if v["far"] and not v["solo"]]),
        "distant_unsettled": counts([v for v in values if v["far"] and v["unresolved"]]),
        "distant_settled": counts([v for v in values if v["far"] and not v["unresolved"]]),
        "distant_single": counts([v for v in values if v["far"] and not v["multiple"]]),
        "distant_single_settled": counts(
            [v for v in values if v["far"] and not v["multiple"] and not v["unresolved"]]
        ),
    }


def run():
    projects = read("accumulation")
    readers = {r["id"]: r for v in projects for r in v["readers"]}
    sources = {w["slot"]: w for v in projects for w in v["writers"]}
    expected = set()
    pairs = set()
    for k, r in readers.items():
        narrow = {s for u in r["first"]["probes"] for s in u["read"]}
        wide = {s for u in r["wider"]["probes"] for s in u["read"]}
        for j, u in enumerate(r["wider"]["probes"]):
            assert set(u["read"]) <= set(u["lookup"])
            for s in u["lookup"]:
                expected.add((k, s, j, "wider"))
                if s in narrow - wide and s in r["first"]["probes"][j]["read"]:
                    expected.add((k, s, j, "first"))
                    pairs.add((k, s))
                    for i, _ in enumerate(sources[s]["wider"]["registered"]):
                        expected.add((k, s, j, "single_" + str(i)))
    assert len(pairs) == 3
    rows = []
    detail = collections.defaultdict(dict)
    by_pair = collections.defaultdict(list)
    for r in read("scope"):
        k, s, j, policy = [r[t] for t in ("id", "slot", "index", "policy")]
        expected.remove((k, s, j, policy))
        x = verify_target(r, readers[k], sources[s], j, policy)
        if policy == "wider":
            rows.append(x)
            by_pair[k, s].append(x)
        if (k, s) in pairs:
            detail[k][policy] = dict(solo=x["solo"], lookup=x["lookup"], unresolved=x["unresolved"])
    assert not expected
    across = [
        dict(
            solo=any(z["solo"] for z in group),
            pooled=any(z["pooled"] for z in group),
            lookup=any(z["lookup"] for z in group),
        )
        for group in by_pair.values()
    ]
    assert len(across) == 922 and sum(z["pooled"] for z in across) == 158
    assert len(rows) == 955 and sum(r["pooled"] for r in rows) == 167
    cross = collections.Counter()
    for x in across:
        cross[
            "both"
            if x["pooled"] and x["solo"]
            else "prefix"
            if x["pooled"]
            else "solo"
            if x["solo"]
            else "neither"
        ] += 1
    reproductions = read("contention")
    assert len(reproductions) == 12
    combinations = set()
    for r in reproductions:
        k, s = r["id"], r["lost"]
        assert (k, s) in pairs
        j = next(i for i, z in enumerate(readers[k]["first"]["probes"]) if s in z["read"])
        u = readers[k]["wider"]["probes"][j]
        assert u["read"] == [r["retained"]] and sorted([s, r["retained"]]) == sorted(r["order"])
        assert r["stored"] == 2 and set(r["read"]) <= set(r["order"])
        assert r["policy"] in ("first", "wider")
        combinations.add((k, s, r["policy"], r["order"][0]))
    assert len(combinations) == 12
    return dict(
        occurrences=table(rows),
        pairs=dict(**counts(across), outcomes=dict(cross)),
        losses=detail,
        contention=reproductions,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    report = run()
    encoded = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    where = P / "scope-results.json"
    if parser.parse_args().write and not where.exists():
        where.write_bytes(encoded)
    assert where.read_bytes() == encoded
    print(report["pairs"])
    print("Eligible locations", report["occurrences"]["distant"])
