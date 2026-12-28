"""Trace every identified historical target and all 2026 traffic through projected file links."""

import argparse
import json
from collections import defaultdict

if __package__:
    from .citation_frame import YEAR_STOP
    from .file_calendar import timelines
    from .other_files import PLANS, Office, affected, ceiling, intervals, tests
    from .slate_checks import table
    from .threads import check
    from .verify import records, rows
else:
    from citation_frame import YEAR_STOP
    from file_calendar import timelines
    from other_files import PLANS, Office, affected, ceiling, intervals, tests
    from slate_checks import table
    from threads import check
    from verify import records, rows


def inputs():
    pairs = defaultdict(dict)
    slates = {s["id"]: s for s in records("slates")}
    depth = {s["id"]: s for s in records("slate-depth")}
    for r in rows("slate-choices"):
        k = r["id"]
        s, a = slates[k], depth[k]
        assert s["project"] == r["project"] and s["older"] == r["older"]
        assert a["twenty"][:5] == [c["head"] for c in s["candidates"]]
        i = int(r["pos"])
        assert i not in pairs[r["project"]]
        pairs[r["project"]][i] = (r, a)
    assert sum(map(len, pairs.values())) == 986
    return pairs


def hit(pool, key):
    return pool.index(key) + 1 if key in pool else 0


def candidates(item, positions):
    r, a = item
    commit = r["id"]
    source = positions[r["older"]]
    index = positions[commit]
    tags = a["components"]
    s = dict(git=a["twenty"][:5], wide=a["twenty"], **tags)
    assert set(tags) == {"history", "nearby", "patch", "text"}
    s["union"] = list(dict.fromkeys(v for values in tags.values() for v in values))
    lists = {k: [positions[v] for v in vs] for k, vs in s.items()}
    for menu in lists.values():
        assert len(menu) == len(set(menu)) and all(i < index for i in menu)
    assert hit(lists["git"], source) == int(r["git"])
    return lists


def spare(pool, menu, changed, history):
    others = (j for j in pool if j not in menu and not changed.intersection(affected(history[j])))
    extra = next(others, None)
    if extra is None:
        return menu, None
    return menu[:4] + [extra], extra


def opportunity(source, updated, starts, reverse, j):
    base, neighbors = source

    def in_review(group, goal):
        return any(p in goal and starts.get(p, j + 1) <= j for p in group)

    b = in_review(base, updated)
    ok = dict(
        base=b,
        one=b or in_review(neighbors[:1], updated),
        five=b or in_review(neighbors, updated),
        read=b or in_review(base, reverse),
    )
    return {k: int(v) for k, v in ok.items()}


def trace(h, d, offers, controller, interval, named, origins, positions, i, selected, returned):
    r, a = named
    events = h["events"]
    j = positions[r["older"]]
    actions = d["changes"]
    query = affected(actions[i])
    previous = affected(actions[j])
    assert i == int(r["pos"]) == positions[r["id"]] > j
    assert events[i][1] - events[j][1] >= 7 * 86400
    overlap = len(query & previous)
    assert int(r["shared"]) == overlap
    seen, active, steady = ceiling(i, j, query, interval, controller.starts)
    base, extra = origins[j]
    crossing = opportunity(origins[j], query, controller.starts, selected, j)
    assert crossing["base"] == int(bool(steady.intersection(previous)))
    if not steady:
        assert not crossing["five"]
    menu = candidates(named, positions)
    g = menu["git"]
    row = dict(
        project=h["project"],
        period=r["period"],
        id=r["id"],
        older=r["older"],
        pos=i,
        prior=j,
        days=int(r["days"]),
        kind=r["grade"][0],
        fate=r["fate"],
        origin=r["origin_code"],
        offered=int(j in offers),
        shared=overlap,
        edit=len(query),
        seen=len(seen),
        active=len(active),
        steady=len(steady),
        base_paths=len(base),
        neighbors=len(extra),
        review_extra=len(selected),
        absent=int(not query),
        outside=int(not query.intersection(previous)),
    )
    for name, m in menu.items():
        row[name] = int(j in m)
        row[name + "_count"] = len(m)
    for name in PLANS:
        q = returned[name]
        rank = hit(q, j)
        assert bool(rank) == bool(crossing[name] and j in offers)
        row[name] = crossing[name]
        row[name + "_rank"] = rank
        row[name + "_count"] = len(q)
        row[name + "_more"] = len(set(q) - set(g))
        row[name + "_all"] = int(bool(rank) or j in g)
    for label, group in (("reserve_patch", menu["patch"]), ("reserve_file", returned["five"])):
        revised, extra = spare(group, g, query, actions)
        row[label] = int(j in revised)
        row[label + "_replace"] = int(extra is not None)
        row[label + "_append"] = int(j in revised or j in g)
        if row[label] > row["git"]:
            assert row["outside"] and extra == j
        if row[label] < row["git"]:
            assert len(g) == 5 and g[4] == j
    evidence = dict(
        id=r["id"],
        project=r["project"],
        position=i,
        old=j,
        added=origins[j][1],
        later=selected,
        known=sorted(seen),
        available=sorted(active),
        stable=sorted(steady),
        candidates=menu,
        returns=returned,
    )
    return row, evidence


def collect():
    pairs = inputs()
    scores = []
    evidence = []
    log = []
    links = []
    for history, d, offered, stats in timelines():
        name = history["project"]
        tasks = pairs.pop(name, {})
        queue = Office()
        actions = d["changes"]
        ages = intervals(actions)
        position = {a[0]: j for j, a in enumerate(history["events"])}
        targets = {position[r["older"]] for r, a in tasks.values()}
        origins = {}
        assert len(actions) == len(position)
        for i, (current, (head, date, *_)) in enumerate(zip(actions, history["events"])):
            assert queue.window.index == i
            if date >= YEAR_STOP or i in tasks:
                near, returned = queue.before(affected(current))
                if date >= YEAR_STOP:
                    log.append(
                        dict(
                            project=name,
                            id=head,
                            pos=i,
                            neighbors=len(near),
                            **{k: len(returned[k]) for k in PLANS},
                        )
                    )
                if i in tasks:
                    r, e = trace(
                        history,
                        d,
                        offered,
                        queue,
                        ages,
                        tasks[i],
                        origins,
                        position,
                        i,
                        near,
                        returned,
                    )
                    scores.append(r)
                    evidence.append(e)
            locations = queue.commit(current, i in offered, i in targets)
            if i in targets:
                origins[i] = locations
            if i in offered:
                links.append(
                    dict(
                        project=name,
                        id=head,
                        pos=i,
                        base=len(locations[0]),
                        extra=len(locations[1]),
                        neighbors=",".join(map(str, locations[1])),
                    )
                )
        assert set(origins) == targets
    assert (
        not pairs
        and len(log) == 23979
        and len(scores) == len(evidence) == 986
        and len(links) == 5139
    )
    assert len({r["id"] for r in scores}) == 986
    mapped = {(r["later"], r["earlier"]): int(r["rule16"]) for r in rows("advance-policy")}
    for r in scores:
        if (r["id"], r["older"]) in mapped:
            assert mapped[r["id"], r["older"]] == r["offered"]
    return scores, evidence, log, links


def emit(write):
    tests()
    scores, evidence, log, links = collect()
    table("file-routes", scores, write)
    table("file-volumes", log, write)
    table("file-suggestions", links, write)
    check(
        "file-routes.jsonl",
        "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in evidence),
        write,
    )
    print(
        "Reconstructed", len(scores), "pairs and", len(log), "reviews using", len(links), "offers"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    emit(p.parse_args().write)
