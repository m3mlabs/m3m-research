"""Vary the composition of an equally long extension of the original Git shortlist."""

import argparse
import itertools
import json
from collections import Counter

from file_routes import hit
from slate_checks import table
from threads import check
from verify import records, rows

ORDER = ("patch", "text", "history", "nearby")
ORDERS = list(itertools.permutations(ORDER))
CAPS = (1, 5, 15)
MODES = ("forward", "enriched")
LOCATIONS = ("primary", "all")
ROUTES = ("git", "pool", "recent", "prioritized")


def extra(menu, initial):
    used = set(initial)
    result = []
    for x in menu:
        if x not in used:
            result.append(x)
            used.add(x)
    return result


def component(c, order):
    merged = [c[k][p] for p in range(5) for k in order if len(c[k]) > p]
    first = c["git"]
    assert set(merged) == set(c["union"])
    return extra(merged + c["wide"], first)


def follow(c, returned):
    first = c["git"]
    assert first == c["wide"][:5] and len(set(c["wide"])) == len(c["wide"]) == 20
    assert returned == sorted(set(returned), reverse=True)
    memory = extra(returned, first)
    ranking = c["wide"][5:]
    overlap = [p for p in ranking if p in memory]
    recent = extra(memory + ranking, first)
    guided = extra(overlap + memory + ranking, first)
    assert set(guided) == set(recent)
    assert set(guided[: len(memory)]) == set(memory)
    for menu in (recent, guided):
        assert len(menu) >= 15 and not set(menu) & set(first)
    return len(memory), recent, guided


def read():
    lists = {(r["id"], r["mode"]): r for r in records("neighbor-lists")}
    summary = {(r["id"], r["policy"]): r for r in rows("neighbor-jobs")}
    point = {r["later"]: r for r in rows("statement-gaps")}
    for e in records("file-routes"):
        c = e["candidates"]
        target = e["old"]
        job = e["id"]
        if target in c["wide"]:
            assert hit(c["wide"], target) == int(point[job]["rank"])
        else:
            assert not 1 <= int(point[job]["rank"]) <= 20
        choices = [hit(component(c, order), target) for order in ORDERS]
        for arm in MODES:
            menus = lists.pop((job, arm))
            r = summary.pop((job, arm))
            assert menus["older"] == r["source"] == point[job]["earlier"]
            assert menus["project"] == r["project"] == e["project"]
            a = dict(
                id=job,
                source=r["source"],
                project=e["project"],
                policy=arm,
                period=r["period"],
                shared=int(r["shared"]),
                used=int(r["used"]),
                rank=int(point[job]["rank"]),
                base=int(target in c["git"]),
                git=hit(c["wide"][5:], target),
                pool=choices[0],
            )
            assert a["base"] == int(r["git_git"])
            for k in LOCATIONS:
                m, rec, prio = follow(c, menus[k])
                assert m == int(r["git_new" if k == "all" else "git_primary_new"])
                a.update(
                    {
                        k + "_slots": m,
                        k + "_recent": hit(rec, target),
                        k + "_prioritized": hit(prio, target),
                    }
                )
                assert int(r[k + "_hit"]) == int(target in menus[k])
            a["missing_point"] = int(a["used"] and point[job]["direct"] == "0")
            a["extra_point"] = int(a["used"] and not a["base"] and int(r["all_hit"]))
            if a["extra_point"] and arm == "forward":
                # Cross-check against the three published case readings.
                assert a["missing_point"] and point[job]["first"] == "0"
            yield a, choices
    assert not lists and not summary


def contrast(trials, selected, left, right):
    improved = [r for r in trials if selected(r, right) and not selected(r, left)]
    harmed = [r for r in trials if selected(r, left) and not selected(r, right)]

    def counts(seq):
        return dict(
            n=len(seq),
            projects=len({r["project"] for r in seq}),
            sources=len({r["source"] for r in seq}),
        )

    return dict(gains=counts(improved), losses=counts(harmed))


def analyze(trials, where, cap, fill):
    def size(r):
        return cap if fill else min(cap, r[where + "_slots"])

    def picked(r, k):
        key = k if k in ("git", "pool") else where + "_" + k
        return bool(r["base"] or 0 < r[key] <= size(r))

    values = {k: sum(picked(r, k) for r in trials) for k in ROUTES}
    change = {k: contrast(trials, picked, "git", k) for k in ROUTES[1:]}
    for k, v in change.items():
        assert v["gains"]["n"] - v["losses"]["n"] == values[k] - values["git"]
    return dict(
        n=len(trials),
        projects=len({r["project"] for r in trials}),
        sources=len({r["source"] for r in trials}),
        first=sum(r["base"] for r in trials),
        active=sum(bool(size(r)) for r in trials),
        places=sum(map(size, trials)),
        hits=values,
        vs_git=change,
    )


def results(choices):
    summary = {}
    ties = []
    tests = {
        "all": lambda x: True,
        "past": lambda x: x["period"] == "past",
        "recent": lambda x: x["period"] == "recent",
        "separate": lambda x: not x["shared"],
        "used": lambda x: x["used"],
        "outside": lambda x: x["project"] != "django/django",
    }
    for arm in MODES:
        sample = [(r, vals) for r, vals in choices if r["policy"] == arm]
        assert len(sample) == 986
        for loc, cap, fill in itertools.product(LOCATIONS, CAPS, (False, True)):
            label = "_".join((arm, loc, str(cap), "full" if fill else "matched"))
            group = {
                k: analyze([r for r, _ in sample if cond(r)], loc, cap, fill)
                for k, cond in tests.items()
            }
            scores = []
            for j, order in enumerate(ORDERS):
                points = sum(
                    bool(r["base"] or 0 < v[j] <= (cap if fill else min(cap, r[loc + "_slots"])))
                    for r, v in sample
                )
                scores.append(points)
                ties.append(dict(contrast=label, order="/".join(order), hits=points))
            assert group["all"]["hits"]["pool"] == scores[0]
            group["order_range"] = [min(scores), max(scores)]
            summary[label] = group
    return summary, ties


def test():
    c = dict(git=list(range(5)), wide=list(range(20)))
    assert follow(c, [4, 3]) == (0, list(range(5, 20)), list(range(5, 20)))
    n, r, g = follow(c, [33, 28, 7, 4, 2])
    assert (n, r[:6], g[:6]) == (3, [33, 28, 7, 5, 6, 8], [7, 33, 28, 5, 6, 8])
    c.update(history=[], text=[1, 11], nearby=[12], patch=[22, 11], union=[11, 12, 1, 22])
    assert component(c, ORDER)[:5] == [22, 12, 11, 5, 6]


def main(write):
    test()
    a = list(read())
    t = [r for r, v in a]
    counts = Counter(r["policy"] for r in t if r["extra_point"])
    assert counts == dict(forward=3, enriched=26)
    report, ties = results(a)
    table("extra-places", t, write)
    table("extra-orders", ties, write)
    check("extra-counts.json", json.dumps(report, sort_keys=True, indent=2) + "\n", write)
    for arm in MODES:
        for cap in CAPS:
            name = f"{arm}_all_{cap}_matched"
            score = report[name]["all"]
            print(name, score["places"], *score["hits"].values())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
