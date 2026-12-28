"""Reconstruct registration, returned endpoints and their exact temporal eligibility."""

import argparse
import json
from collections import Counter

if __package__:
    from .citation_frame import sha
    from .citation_store import TEXT
    from .file_routes import hit
    from .move_sample import BINARY
    from .neighbor_plan import ARMS, jobs, validate
    from .slate_checks import table
    from .slate_design import signature
    from .threads import check
    from .verify import records
else:
    from citation_frame import sha
    from citation_store import TEXT
    from file_routes import hit
    from move_sample import BINARY
    from neighbor_plan import ARMS, jobs, validate
    from slate_checks import table
    from slate_design import signature
    from threads import check
    from verify import records


def previous():
    data = {}
    for label, prefix in (("full", "advance"), ("reduced", "projected-advance")):
        actual = {
            (p["project"], r["pos"]): r.get("entry")
            for p in records(prefix + "-review")
            for r in p["rows"]
        }
        for s in records(prefix + "-screen"):
            for e in s["rows"]:
                if not e["write"]:
                    continue
                k = (s["project"], e["pos"])
                if e["tree"] != "checked":
                    data[k, label] = "blocked"
                    continue
                old = actual[k]
                assert bool(e["spans"]) == bool(old)
                initial = [[sha(name), lo, hi] for name, lo, hi in e["spans"]]
                final = []
                if old:
                    for path in old["registered"]:
                        name, span = path.rsplit(":", 1)
                        a, b = span.split("-")
                        final.append([sha(name), int(a), int(b)])
                data[k, label] = (initial, final)
    return data


def prior(old, k, paths, r, registered):
    def hashed(spans):
        return [[paths[p], a, b] for p, a, b in spans]

    def judge(a, b):
        if a == b:
            return "same" if a else "none"
        if not b:
            return "loss"
        return "gain" if not a else "different"

    before = hashed(r["spans"])
    after = hashed(registered)
    result = {}
    for label in ("full", "reduced"):
        value = old.get((k, label), "absent")
        if isinstance(value, str):
            result[label + "_proposal"] = result[label + "_result"] = value
        else:
            result[label + "_proposal"] = judge(value[0], before)
            result[label + "_result"] = judge(value[1], after)
    return result


def register(name, row, ev):
    rev = row["task"]["rev"]
    expected = sha(TEXT.format(slot=sha("release|" + name + "|" + rev)[:16], short=rev[:11]))
    assert ev["reason"] == expected
    steps = ev["steps"]
    if not row["spans"] or ev.get("blocked"):
        assert not steps and "accepted" not in ev
        return []
    if "accepted" not in ev:
        assert steps == ["refused"] * (1 + int(bool(row["fallback"])))
        return []
    a = ev["accepted"]
    assert a in ("spans", "fallback") and row[a]
    assert steps == (["refused"] if a == "fallback" else []) + ["confirmed"]
    assert 0 <= ev["adjusted"] <= len(row[a])
    return row[a]


def combine(calls, posted, j):
    addresses = {r["p"] for r in calls}
    registered = {x[0] for x in posted.get(j, [])}
    positions = {}
    direct = set()
    sited = set()
    total_sites = total_returns = elsewhere = 0
    for r in calls:
        assert all(r["sites"]) or not r["sites"]
        total_sites += len(r["sites"])
        returned = set()
        elsewhere += len(r["elsewhere"])
        for z, group in enumerate([*r["sites"], r["elsewhere"]]):
            for k, drifted, broken in group:
                assert k in posted and k not in returned
                assert 0 <= max(broken, drifted) <= len(posted[k])
                assert min(broken, drifted) >= 0
                assert positions.setdefault(k, (drifted, broken)) == (drifted, broken)
                if r["p"] in {x[0] for x in posted[k]}:
                    direct.add(k)
                if z < len(r["sites"]):
                    sited.add(k)
                returned.add(k)
        total_returns += len(returned)
    descending = sorted(positions, reverse=True)
    rank = hit(descending, j)
    drift, broken = positions.get(j, (0, 0))
    return dict(
        calls=len(calls),
        sites=total_sites,
        raises=total_returns,
        elsewhere=elsewhere,
        distinct=len(descending),
        registered_here=int(bool(registered & addresses)),
        rank=rank,
        sited=int(j in sited),
        direct=int(j in direct),
        drift=drift,
        broken=broken,
        unchanged=int(rank > 0 and drift == broken == 0),
        all_direct=len(direct),
        all_sited=len(sited),
        all_pending=sum(bool(x or y) for x, y in positions.values()),
    ), descending


def jobs_for(plan, job, log, old):
    h, d, assignments, _, _ = job
    name = h["project"]
    assert name == log["project"] and log["cli"] == BINARY
    mode = log["mode"]
    schedule = iter(log["events"])
    posted = {}
    writers = []
    session = []
    details = []
    for row in plan["rows"]:
        task = row["task"]
        i = task["i"]
        read = "parent" in task
        save = "save" in task and (mode == "enriched" or task["save"] == "forward")
        if not save and not read:
            continue
        r = next(schedule)
        assert r["i"] == i and r["prior"] == len(posted) and r["inputs"] == signature(row)
        assert ("registration" in r) == save and ("query" in r) == ("extra" in r) == read
        if read:
            t = assignments[i]
            j = t["old"]
            assert j < i and t["id"] == task["rev"]
            for label in ("query", "extra"):
                assert [c["p"] for c in row[label] if c["why"] == "ok"] == [
                    z["p"] for z in r[label]
                ]
            audit = dict(
                project=name, mode=mode, id=task["rev"], older=h["events"][j][0], prior=len(posted)
            )
            evidence = dict(audit)
            for key, calls in [
                ("primary", r["query"]),
                ("extra", r["extra"]),
                ("all", r["query"] + r["extra"]),
            ]:
                metrics, menu = combine(calls, posted, j)
                audit.update({key + "_" + k: v for k, v in metrics.items()})
                evidence[key] = menu
            assert bool(audit["all_rank"]) == (
                bool(audit["primary_rank"]) or bool(audit["extra_rank"])
            )
            session.append(audit)
            details.append(evidence)
        if save:
            reg = r["registration"]
            spans = register(name, row, reg)
            if spans:
                posted[i] = spans
            writers.append(
                dict(
                    project=name,
                    mode=mode,
                    id=task["rev"],
                    pos=i,
                    forward=int(task["save"] == "forward"),
                    eligible=sum(v["why"] == "ok" for v in row["source"]),
                    planned=len(row["spans"]),
                    confirmed=len(spans),
                    retry=int("refused" in reg["steps"]),
                    blocked=int(reg.get("blocked", False)),
                    adjusted=reg.get("adjusted", 0),
                    calls=len(reg["steps"]),
                    **prior(old, (name, i), d["paths"], row, spans),
                )
            )
    assert not list(schedule)
    return writers, session, details


def replay():
    old = previous()
    runs = iter(records("neighbor-replay"))
    queue = iter(records("neighbor-plan"))
    tables = [[], [], []]
    for job in jobs():
        plan = next(queue)
        validate(plan, job)
        for policy in ARMS:
            log = next(runs)
            assert log["mode"] == policy
            t = jobs_for(plan, job, log, old)
            for group, items in zip(tables, t):
                group.extend(items)
    assert not list(queue) and not list(runs)
    writes, cases, details = tables
    assert len(writes) == 3797 + 4568 and len(cases) == len(details) == 1972
    return tables


def emit(write):
    writers, cases, details = replay()
    table("neighbor-registrations", writers, write)
    table("neighbor-calls", cases, write)
    check(
        "neighbor-lists.jsonl",
        "".join(json.dumps(d, sort_keys=True, separators=(",", ":")) + "\n" for d in details),
        write,
    )
    print("Confirmed", Counter(r["mode"] for r in writers if r["confirmed"]))
    print("Whole file lookups", sum(t["all_calls"] for t in cases))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    emit(p.parse_args().write)
