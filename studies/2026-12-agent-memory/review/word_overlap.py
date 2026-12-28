"""Replay the word-only ranking and compare it with Git and reader choices offline."""

import argparse
import json
from collections import Counter

if __package__:
    from .slate_checks import table
    from .slate_design import ARMS
    from .threads import check
    from .verify import records, rows
else:
    from slate_checks import table
    from slate_design import ARMS
    from threads import check
    from verify import records, rows


EARLY = ("header", *ARMS)


def rank(query_terms, menu, target, order, options, expected):
    assert len(options) == len(menu) == len(order) == 5
    assert set(menu) == set(order) and target in menu
    points = {}
    counts = Counter()
    for head, data in zip(order, options):
        assert data["digest"] == expected[head]
        hist = data["overlaps"]
        assert len(hist) == 5 and all(isinstance(x, int) and x >= 0 for x in hist)
        assert sum(hist) <= min(data["words"], query_terms)
        counts.update(dict(enumerate(hist, 1)))
        points[head] = sum(x * (60 // d) for d, x in enumerate(hist, 1))
    # A query term seen in d options must contribute exactly d observations at that level.
    assert all(v % d == 0 for d, v in counts.items())
    assert sum(v // d for d, v in counts.items()) <= query_terms
    assert sum(points.values()) == 60 * sum(v // d for d, v in counts.items())
    ordered = sorted(menu, key=points.__getitem__, reverse=True)
    peak = points[ordered[0]]
    tied = list(points.values()).count(peak)
    return dict(
        rank=ordered.index(target) + 1,
        chosen=ordered[0],
        ties=tied,
        target=points[target],
        top=peak,
        positive=sum(v > 0 for v in points.values()),
        fair60=60 // tied if points[target] == peak else 0,
    )


def test():
    # A repeated query term votes once. Three tied candidates inherit Git order.
    menu = "acbed"
    options = [dict(digest=x, words=3, overlaps=[0, 0, int(x in "abc"), 0, 1]) for x in "edbca"]
    actual = rank(2, menu, "b", "edbca", options, {x: x for x in menu})
    assert actual == dict(rank=3, chosen="a", ties=3, target=32, top=32, positive=5, fair60=20)
    empty = [dict(digest=x, words=0, overlaps=[0] * 5) for x in menu]
    r = rank(2, menu, "a", menu, empty, {x: x for x in menu})
    assert r["rank"] == 1 and r["fair60"] == 12 and r["positive"] == 0 and r["ties"] == 5


def evaluate(late):
    sources = rows("late-choices" if late else "slate-choices")
    menus = {r["id"]: [v["head"] for v in r["candidates"]] for r in records("slates")}
    lengths = {r["head"]: r["pieces"] for r in records("slate-material")}
    order = {r["id"]: r["order"] for r in records("slate-orders")}
    assert len(order) == 606 and len(sources) == len({r["id"] for r in sources}) == 986
    if late:
        arms = ("late",)
        shown = {(r["id"], r["head"]): r["shown"] for r in records("late-writes")}
        earlier = {r["id"]: r for r in rows("slate-lexical")}
    else:
        arms = EARLY
        texts = {r["head"]: r["forms"] for r in records("slate-writes")}

    pool = records("late-words" if late else "slate-words")
    profiles = {(t["id"], t["arm"]): t for t in pool}
    assert len(profiles) == len(pool)
    for r in sources:
        k, target, git = r["id"], r["older"], int(r["git"])
        assert (target in menus[k]) == bool(git) == (k in order)
        if git:
            assert menus[k][git - 1] == target
        item = dict(id=k, period=r["period"], project=r["project"], older=target, git=git)
        if late:
            e = earlier[k]
            assert all(str(v) == e[name] for name, v in item.items())
            item["note"] = int(e["note"])
        for arm in arms:
            if arm != "header":
                item["reader_" + arm] = int(r[arm]) if r[arm] else None
                assert bool(r[arm]) or (late and git)
            if not git:
                item[arm] = 0
                continue
            if late and not r[arm]:
                item[arm] = None
                continue
            t = profiles.pop((k, arm))
            assert t["query"] == lengths[k]["query"]["digest"]
            assert 0 <= t["words"] <= 10000
            assert t["words"] == item.setdefault("query_words", t["words"])
            expected = {h: shown[k, h] if late else texts[h][arm]["digest"] for h in order[k]}
            a = rank(t["words"], menus[k], target, order[k], t["options"], expected)
            item[arm] = a.pop("rank")
            for label, value in a.items():
                item[arm + "_" + label] = value
        yield item
    assert not profiles


def compare(data, key, before):
    state = Counter((r[before] == 1, r[key] == 1) for r in data)
    return dict(
        gains=state[False, True],
        losses=state[True, False],
        both=state[True, True],
        neither=state[False, False],
    )


def describe(data, key):
    keep = [r for r in data if r[key] is not None]
    active = [r for r in keep if r["git"]]
    out = dict(
        n=len(keep),
        missing=len(data) - len(keep),
        reachable=len(active),
        one=sum(r[key] == 1 for r in keep),
        two=sum(r[key] in (1, 2) for r in keep),
        positions=Counter(str(r[key]) for r in keep),
        top_ties=sum(r[key + "_ties"] > 1 for r in active),
        positive=sum(r[key + "_top"] > 0 for r in active),
        positive_target=sum(r[key + "_target"] > 0 for r in active),
        positive_options=sum(r[key + "_positive"] for r in active),
        fair=round(sum(r[key + "_fair60"] for r in active) / 60, 6),
        git=compare(keep, key, "git"),
    )
    if key != "header":
        out["reader"] = compare(keep, key, "reader_" + key)
    if key in ("note", "both", "late"):
        x = {"note": "excerpt", "both": "source", "late": "note"}[key]
        out[x] = compare(keep, key, x)
        if key == "late":
            out["early_complete"] = compare(active, key, x)
    return out


def run(late, write):
    test()
    data = list(evaluate(late))
    stem = ("late" if late else "slate") + "-lexical"
    table(stem, data, write)
    out = {}
    for when, n in [("past", 739), ("recent", 247)]:
        group = [r for r in data if r["period"] == when]
        assert len(group) == n
        arms = ("late",) if late else EARLY
        out[when] = {k: describe(group, k) for k in arms}
        print(when, n, {k: out[when][k]["one"] for k in arms})
    check(stem + ".json", json.dumps(out, indent=2, sort_keys=True) + "\n", write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--late", action="store_true")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    run(a.late, a.write)
