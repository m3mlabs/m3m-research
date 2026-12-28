"""Match old and new trajectories, on the same pointers at the same revision."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from advance import read as newer
from advance_frame import frame, projects
from advance_ranks import insufficient
from advance_store import cost, report, sources
from citation_history import PAPER, build, index_projects, production
from citation_history import read as older
from citation_store import screen, stored
from threads import check
from ticket_paths import emit_table


def chosen(prefix, kind):
    return {
        r["project"]: r
        for r in map(
            json.loads, (PAPER / f"projected-{prefix}-{kind}.jsonl").read_text().splitlines()
        )
    }


def overlap(initial, later):
    counts = Counter()
    issues = []
    if initial is None:
        return counts, issues
    prior = set()
    for i, a in initial.items():
        b = later[i]
        if "alerts" in a and "alerts" in b:
            counts.update(common=1, items=len(prior))
            for key in ("pending", "alerts"):

                def subset(row):
                    if key == "pending":
                        return {j: True for j in row[key] if j in prior}
                    return {item["pos"]: item for item in row[key] if item["pos"] in prior}

                old, new = subset(a), subset(b)
                counts[key + "_overlap"] += len(old.keys() & new.keys())
                for j in sorted(old.keys() | new.keys()):
                    if old.get(j) != new.get(j):
                        issues.append([i, key, j, old.get(j), new.get(j)])
        if "entry" in a and "entry" in b:
            counts["attempts"] += 1
            if a["entry"] != b["entry"]:
                issues.append([i, "entry", i, a["entry"], b["entry"]])
            if a["entry"]["written"] and b["entry"]["written"]:
                prior.add(i)
    counts.update(shared=len(prior), discrepancies=len(issues))
    return counts, issues


def controls():
    def saved(p):
        return dict(entry=dict(written=True, registered=[p]))

    def reading(positions):
        return dict(pending=list(positions), alerts=[dict(pos=i, total=1) for i in positions])

    a = {2: saved(2), 3: {}, 4: reading([2])}
    b = {2: saved(2), 3: saved(3), 4: reading([2, 3])}
    assert not overlap(a, b)[1]
    b[4]["alerts"][0]["total"] = 2
    assert len(overlap(a, b)[1]) == 1
    b[4]["pending"] = []
    assert len(overlap(a, b)[1]) == 2
    b[2] = saved(1)
    assert len(overlap(a, b)[1]) == 3


def validate_view(now, before, counts):
    paths = set()
    assert now.keys() == before.keys()
    for j, r in now.items():
        pre = before[j]
        assert pre["tree"] == r["original"]
        counts["replayed"] += 1
        counts["was_" + r["original"]] += 1
        counts["now_" + r["tree"]] += 1
        if r["tree"] == "checked":
            if pre["tree"] == "checked":
                assert all(r[k] == v for k, v in pre.items())
            for name, lo, hi in r.get("spans", []):
                assert production(name) and name.split("/")[0] and lo <= hi
                assert not {".git", ".agents", ".claude", ".codex", ".m3m", "..", "."} & set(
                    p.lower() for p in Path(name).parts
                )
                paths.add(name)
        assert r["eligible"] == len(paths) and 0 <= r["present"] <= len(paths)
        assert 0 <= r["projected_bytes"] <= 4 * 1024**2 * r["present"]
        assert re.fullmatch("[0-9a-f]{64}", r["signature"])
        counts["present"] += r["present"]
        counts["bytes"] += r["projected_bytes"]
    counts["paths"] += len(paths)


def direct(label, phase, data, results, exceptions):
    advance = label == "advance"
    prior = newer if advance else older
    plans = chosen(label, "screen")
    assert len(plans) == (29 if advance else 10)
    if phase != "screen":
        returns = chosen(label, "review")
        assert returns.keys() == plans.keys()
        full = iter(prior("review"))
    inventory = iter(prior("screen"))
    batches = projects(data) if advance else index_projects(data[1])
    for cal, sites, revs in batches:
        name = cal["project"]
        retired = next(inventory)
        before = screen(cal, sites, revs, retired)
        lacked = any(v["tree"] != "checked" for v in before.values())
        assert lacked == (name in plans)
        chosen_plan = plans.pop(name) if lacked else retired
        counts = Counter(projects=1, affected=int(lacked))
        if phase == "screen":
            jobs = screen(cal, sites, revs, chosen_plan)
        else:
            original = next(full)
            old = stored(cal, sites, revs, retired, original)
            rl = returns.pop(name) if lacked else original
            jobs, saved, paths, triggers = stored(cal, sites, revs, chosen_plan, rl)
            observations = {r["pos"]: r for r in rl["rows"]}
            initial = {r["pos"]: r for r in original["rows"]} if lacked else None
            diffs, issues = overlap(initial, observations)
            counts.update(diffs)
            if issues:
                exceptions[name] = issues
            limited = sorted(
                j
                for j in set(cal["sources"]) | set(cal["traffic"])
                if jobs[j]["tree"] != "checked" or insufficient(sites[j])
            )
            counts.update(
                saved=len(saved),
                confirmed=sum(len(r["registered"]) for r in saved.values()),
                retries=sum("retry" in r for r in saved.values()),
                original_saves=len(old[1]),
                lost=len(old[1].keys() - saved.keys()),
                added=len(saved.keys() - old[1].keys()),
                blocked=sum("alerts" not in t for t in triggers.values()),
                previous_blocked=sum("alerts" not in t for t in old[3].values()),
            )
        if lacked:
            validate_view(jobs, before, counts)
        counts.update(
            offered=sum(v["write"] for v in jobs.values()),
            proposed=sum(bool(v.get("spans")) for v in jobs.values()),
            reviewed=sum(v["read"] for v in jobs.values()),
            can_review=sum(
                r["read"] and r["tree"] == jobs[j - 1]["tree"] == "checked" for j, r in jobs.items()
            ),
        )
        results[name] = counts
        if phase != "screen":
            yield name, jobs, saved, paths, triggers, limited, issues
    assert not plans and not list(inventory)
    assert phase == "screen" or (not returns and not list(full))


def observed(label, phase):
    advance = label == "advance"
    stages = frame() if advance else build()
    pool = sources(stages) if advance and phase == "review" else {}
    traffic = []
    per = {}
    differences = {}
    for name, _, _, _, tests, omitted, _ in direct(label, phase, stages, per, differences):
        for i, r in tests.items():
            if (name, i) in pool:
                traffic.append(dict(**pool.pop((name, i)), **cost(r, omitted)))
    total = sum(per.values(), Counter())
    assert (total["offered"], total["reviewed"]) == ((5032, 2908) if advance else (4535, 1430))
    out = dict(projects=per, total=total)
    if phase == "review":
        assert total["previous_blocked"] == (1360 if advance else 446)
        out["differences"] = differences
        if advance:
            for (name, i), r in pool.items():
                assert not i
                traffic.append(dict(**r, **cost({"pos": 0, "available": 0}, [])))
            assert len(traffic) == 1520
            out["traffic"] = report(traffic)
    return out, traffic


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--only", choices=["advance", "citation"])
    p.add_argument("--screen", action="store_true")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    phase = "screen" if a.screen else "review"
    controls()
    for label in [a.only] if a.only else ["advance", "citation"]:
        out, traffic = observed(label, phase)
        print(phase, label, out["total"])
        if traffic:
            emit_table("projected-traffic", traffic, a.write)
        check(
            f"projected-{label}-{phase}.json",
            json.dumps(out, sort_keys=True, indent=2) + "\n",
            a.write,
        )
