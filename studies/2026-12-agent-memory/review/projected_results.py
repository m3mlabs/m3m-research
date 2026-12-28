"""Recompute each affected shortlist, retaining original Git ranks and review costs."""

import argparse
import csv
import json
from bisect import bisect_left
from collections import defaultdict

from advance import PRINCIPAL
from advance import read as newer
from advance_frame import frame, projects
from advance_policy import groups
from advance_ranks import rankings
from advance_results import levels, lookup, rank_table
from advance_store import flags
from citation_history import PAPER, build, index_projects
from citation_history import read as older
from projected import direct
from threads import check
from ticket_paths import emit_table


def targets(label):
    path = "advance-paths" if label == "advance" else "citation-patch-ranks"
    out = defaultdict(list)
    with (PAPER / (path + ".csv")).open(encoding="utf8", newline="") as f:
        for item in csv.DictReader(f):
            row = {
                k: v if k in ("earlier", "later", "group", "grade", "project") else int(v)
                for k, v in item.items()
            }
            if label == "citation":
                row.update(gap=row["missed"], grade=row["group"])
            out[row["project"], row["pos"]].append(row)
    assert sum(map(len, out.values())) == (2171 if label == "advance" else 2420)
    return out


def derive(name, case, cal, sites, jobs, saved, anchors, snapshot, limited, ranks):
    i, j = case["pos"], case["old_pos"]
    assert j < i and snapshot["pos"] == i and name == case["project"]
    valid = "alerts" in snapshot
    prior = bisect_left(limited, i)
    m = case["four"]
    occupied = bool(j in jobs and jobs[j].get("spans"))
    shared = any(cal["paths"][p] in anchors.get(j, set()) for p in sites[i]["paths"])
    row = {
        k: case[k]
        for k in (
            "project",
            "earlier",
            "later",
            "pos",
            "old_pos",
            "index",
            "decision",
            "grade",
            "claim",
            "gap",
            "four",
            "four_n",
        )
    }
    row.update(
        previously=case["checked"],
        checked=int(valid),
        proposed=int(occupied),
        saved=int(j in saved),
        linked=int(shared),
        ready=int(valid and j in saved),
        unknown=int(j in limited or (not valid and j in saved)),
        rank_limit=int(not valid or prior > 0 or case["git_limit"] or case["shortened"]),
        limited=prior,
        prior=snapshot["available"],
        earlier_fresh=int(bool(case["fresh"])),
    )
    if "new" in case:
        row.update(
            {
                k: case[k]
                for k in (
                    "new",
                    PRINCIPAL,
                    "eligible",
                    "reason",
                    "consequence",
                    "days",
                    "intervening",
                )
            }
        )
    parts = flags(snapshot)
    for k, s in parts.items():
        row[k] = int(j in s)
        row[k + "_n"] = len(s)
    assert row["raised"] == row["repeat"] + row["fresh"]
    for k in ("fresh", "raised"):
        rank_key = k + "_up"
        if ranks is not None:
            assert ranks["four"].get(j, 0) == m and len(ranks["four"]) == row["four_n"]
            row[rank_key] = ranks[rank_key].get(j, 0)
            row[rank_key + "_n"] = len(ranks[rank_key])
            row[k + "_extra_n"] = sum(not 0 < ranks["four"].get(t, 0) <= 5 for t in parts[k])
        else:
            assert not parts[k]
            row[rank_key] = m
            row[rank_key + "_n"] = row["four_n"]
            row[k + "_extra_n"] = 0
        row[k + "_appended"] = int(bool(row[k]) or 0 < m <= 5)
        assert (0 < row[rank_key] <= 5) <= row[k + "_appended"]
    row["previous_rank"] = case.get("fresh_up", case.get("four_up"))
    return row


def records(label):
    advance = label == "advance"
    data = frame() if advance else build()
    items = targets(label)
    queries = lookup("queries", ["project", "later"]) if advance else {}
    previous = newer if advance else older
    raw = iter(previous("search"))
    patches = iter(previous("patch" if advance else "patches"))
    sequence = iter(direct(label, "review", data, {}, {}))
    for unit in projects(data) if advance else index_projects(data[1]):
        cal, sites, revs = unit
        name, jobs, saved, anchors, triggers, limited, _ = next(sequence)
        assert cal["project"] == name
        active = {revs[i] for i, t in triggers.items() if t.get("alerts") and (name, i) in items}
        old = next(raw)
        patch = next(patches)
        enhanced = {}
        if active:
            for i, o, _, _, stamp in rankings(unit, old, patch, active):
                if advance:
                    assert queries[name, revs[i]]["signature"] == stamp
                enhanced[i] = levels(o["four"], triggers[i])
        assert len(enhanced) == len(active)
        for i, response in triggers.items():
            for sample in items.pop((name, i), []):
                assert revs[i] == sample["later"] and revs[sample["old_pos"]] == sample["earlier"]
                yield derive(
                    name,
                    sample,
                    cal,
                    sites,
                    jobs,
                    saved,
                    anchors,
                    response,
                    limited,
                    enhanced.get(i),
                )
    assert not items and not list(raw) and not list(patches) and not list(sequence)


def sets(label, items):
    if label == "advance":
        out = groups(items)
    else:
        out = dict(
            early=[r for r in items if r["decision"]],
            undo=[r for r in items if r["grade"] == "B"],
            sample=[r for r in items if r["index"]],
            pairs=items,
        )
        for k in ("claim", "gap"):
            out[k] = [r for r in out["early"] if r[k]]
            out["undo_" + k] = [r for r in out["undo"] if r[k]]
        out["early_outside"] = [r for r in out["early"] if r["project"] != "django/django"]
        assert len(out["early"]) == 384 and len(out["undo"]) == 87
    for group in ("early", "late") if label == "advance" else ("early",):
        out[group + "_recovered"] = [r for r in out[group] if not r["previously"]]
    return out


def describe(items):
    queries = list({(r["project"], r["pos"]): r for r in items}.values())
    d = dict(
        n=len(items),
        projects=len({r["project"] for r in items}),
        reviews=len(queries),
        ranks=rank_table(items),
    )
    for k in (
        "previously",
        "checked",
        "proposed",
        "saved",
        "ready",
        "linked",
        "unknown",
        "rank_limit",
        "earlier_fresh",
        "fresh",
        "raised",
        "repeat",
        "pending",
        "fresh_appended",
        "raised_appended",
    ):
        d[k] = sum(r[k] for r in items)
    d["cost"] = {
        k: sum(r[k + "_n"] for r in queries)
        for k in ("raised", "pending", "fresh", "repeat", "fresh_extra", "raised_extra")
    }
    d["git_5"] = sum(min(5, r["four_n"]) for r in queries)
    d["changed5"] = [
        r["index"] for r in items if (0 < r["fresh_up"] <= 5) != (0 < r["previous_rank"] <= 5)
    ]
    return d


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--only", choices=["advance", "citation"])
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    for label in [a.only] if a.only else ["advance", "citation"]:
        rows = list(records(label))
        aggregate = {k: describe(v) for k, v in sets(label, rows).items()}
        emit_table("projected-" + label + "-ranks", rows, a.write)
        check(
            "projected-" + label + "-results.json",
            json.dumps(aggregate, sort_keys=True, indent=2) + "\n",
            a.write,
        )
        for panel in ["early", "late", "claim", "gap"]:
            if panel not in aggregate:
                continue
            d = aggregate[panel]
            print(label, panel, d["ready"], d["ranks"]["5"], d["cost"]["fresh_extra"])
