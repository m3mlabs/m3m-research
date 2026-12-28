"""Price three attribution radii across all dated changes. Verify the Moto receipt."""

import argparse
import json
from collections import Counter, defaultdict

if __package__:
    from .advance import read as recent
    from .attribution import check as window
    from .citation_frame import histories
    from .citation_history import read as past
    from .verify import records, rows
else:
    from advance import read as recent
    from attribution import check as window
    from citation_frame import histories
    from citation_history import read as past
    from verify import records, rows

RADII = (0, 3, 10)
FLAGS = "engineering tested gap hit ten wide beyond".split()


def key(r):
    return r["later"], r["earlier"]


def moto(q, pos, r):
    (trace,) = records("moto-queue")
    assert (r["project"], r["batch"], r["index"]) == ("getmoto/moto", "reserve", 80)
    assert trace["file"] == "moto/sqs/models.py" and trace["patterns"] == [
        "time.sleep(0.001)",
        "time.sleep(0.01)",
        "queue.wait_for_messages(wait_seconds_timeout)",
    ]
    seq = trace["snapshots"]
    before, a, prior, b, old, c = [s["head"] for s in seq]
    assert q["head"] == c and q["parent"] == old and trace["owner"] == b == r["earlier"]
    assert (
        pos[before] + 1 == pos[a] < pos[prior]
        and pos[prior] + 1 == pos[b] < pos[old]
        and pos[old] + 1 == pos[c]
    )
    assert trace["hits"] == dict(general=[a], specific=[b], short=[b, a])
    assert [s["matches"] for s in seq] == [
        [[], [], []],
        [[294], [], []],
        [[537], [], []],
        [[], [537], []],
        [[], [939], []],
        [[], [], [945]],
    ]
    assert trace["start"] == 537 and trace["line"] == 939
    assert len(trace["messages"]) == 4 and trace["messages"][1] == b and trace["messages"][3] == a
    assert all(pos[h] < pos[c] for h in trace["messages"])
    (file,) = [f for f in q["files"] if f["path"] == trace["file"]]
    assert any(lo <= 939 <= hi and rev == b for lo, hi, rev in file["runs"])
    assert any(lo <= 939 < lo + n for lo, n in file["hunks"])
    assert file["blob"] in (seq[-2]["blob"], seq[-2]["sha"])
    assert (r["rank0"], r["rank10"]) == (3, 25) and r["gap"] and r["beyond"]


def evaluate():
    prior = {p["project"]: {r[0]: i for i, r in enumerate(p["events"])} for p in histories()}
    results = []
    lookup = {r["later"]: r for r in rows("literal-search")}
    short = {v["id"]: v for v in records("slate-depth")}
    for source, file in ((past, "citation-git"), (recent, "advance-ranks")):
        original = {key(r): r for r in rows(file)}
        for g in source("search"):
            name = g["project"]
            pos = prior[name]
            for q in g["queries"]:
                head = q["head"]
                if head not in lookup:
                    continue
                v = lookup.pop(head)
                h = short.pop(head)
                target = v["earlier"]
                ranking = original[head, target]
                assert pos[target] < q["pos"] and name == v["project"]
                counts = {k: Counter() for k in RADII}
                for f in q["files"]:
                    attribution = window(f)
                    for k in RADII:
                        counts[k].update(attribution[k])
                assert counts[0].keys() <= counts[3].keys() <= counts[10].keys()
                item = {k: v[k] for k in ("project", "batch", "index", "later", "earlier", "grade")}
                item.update({k: int(v[k]) for k in FLAGS})
                item["index"] = int(item["index"])
                base = set(h["twenty"][:5])
                extra = set()
                for k in RADII:
                    scores = counts[k]
                    ranked = sorted(scores, key=lambda r: (-scores[r], -pos[r]))
                    assert all(pos[rev] < q["pos"] for rev in ranked)
                    rank = ranked.index(target) + 1 if target in scores else 0
                    first = ranked[:5]
                    if k in (0, 10):
                        assert rank == int(ranking["exact" if k == 0 else "nearby"])
                    if k == 10:
                        assert first == h["components"]["nearby"]
                    item.update(
                        {
                            f"rank{k}": rank,
                            f"size{k}": len(ranked),
                            f"read{k}": len(first),
                            f"new{k}": len(set(first) - base),
                            f"top{k}": int(target in first),
                            f"gain{k}": int(target in first and target not in base),
                        }
                    )
                    extra.update(first)
                item.update(
                    union=int(target in extra),
                    unique=len(extra - base),
                    rescued=int(item["beyond"] and target in extra),
                    left=int(item["beyond"] and target not in extra),
                )
                if head.startswith("d560ff002d6"):
                    moto(q, pos, item)
                results.append(item)
    assert not lookup and not short and len(results) == 2083
    return results


def report(data):
    routes = defaultdict(list)
    for r in rows("statement-routes"):
        routes[key(r)].append(r)
    assert len(routes) == 986

    def summary(seq):
        out = {
            k: sum(v[k] for v in seq)
            for k in [
                *FLAGS,
                "union",
                "unique",
                "rescued",
                "left",
                *(f"{k}{n}" for n in RADII for k in ("read", "new", "top", "gain")),
            ]
        }
        out.update(n=len(seq), projects=len({v["project"] for v in seq}))
        tables = defaultdict(Counter)
        for x in seq:
            if not x["left"] or not x["engineering"]:
                continue
            for r in routes[key(x)]:
                t = tables[r["arm"] + "_" + r["state"]]
                t["n"] += 1
                t.update(
                    {
                        k: int(r[k])
                        for k in "proposed saved checked linked ready unknown raised repeat fresh".split()
                    }
                )
        out["stores"] = dict(tables)
        return out

    groups = {}
    for group in ("all", "citation", "reserve", "early", "advance"):
        cases = [
            r
            for r in data
            if group in ("all", r["batch"]) or group == "early" and r["batch"] != "advance"
        ]
        reports = {"frame": summary(cases)}
        for k in ("engineering", "tested", "gap"):
            reports[k] = summary([r for r in cases if r[k]])
        reports["nine"] = summary([r for r in cases if r["gap"] and r["beyond"]])
        reports["other"] = summary(
            [r for r in cases if r["engineering"] and r["project"] != "django/django"]
        )
        groups[group] = reports
    assert groups["all"]["nine"]["n"] == 9 and groups["all"]["nine"]["gain0"] == 1
    return groups


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    evidence = evaluate()
    totals = report(evidence)
    emit_table("removed-lines", evidence, a.write)
    check("removed-lines.json", json.dumps(totals, indent=2, sort_keys=True) + "\n", a.write)
    print("Additional sources by radius", totals["all"]["engineering"])
