"""Measure registration, path matches, actual returns and incremental search coverage."""

import argparse
import json
from collections import Counter
from statistics import median

from citation_frame import histories
from file_routes import hit
from slate_checks import table
from threads import check
from verify import records, rows

ARMS = ("forward", "enriched")
SEARCH = ("git", "history", "text", "patch", "nearby", "union", "reserve")
PATHS = ("primary", "extra", "all")


def contrast(source, menu, target):
    joined = set(menu) | set(source)
    additional = next((x for x in source if x not in menu), None)
    # Most lists have at most five entries. Leave later positions untouched
    # for the descriptive union of all four lists.
    promoted = menu if additional is None else menu[:4] + [additional] + menu[5:]
    assert len(set(menu) - set(promoted)) <= 1
    return dict(
        git=int(target in menu),
        returned=int(target in source),
        either=int(target in joined),
        new=len(joined) - len(menu),
        old=len(menu),
        both=int(target in source and target in menu),
        promote=int(target in promoted),
        replace=int(additional is not None),
    )


def search_inputs(d, actions):
    menus = dict(d["candidates"])
    git = menus["git"]
    edit = {n // 25 for n in actions[d["position"]]}
    add = [
        j
        for j in menus["patch"]
        if j not in git and not edit.intersection(z // 25 for z in actions[j])
    ]
    menus["reserve"] = git[:4] + add[:1] if add else git
    return menus


def projections():
    import itertools

    scenarios = {r["id"]: r for r in records("file-routes")}
    base = {r["id"]: r for r in rows("file-routes")}
    archive = iter(
        itertools.chain.from_iterable(records("other-files-" + str(i)) for i in range(1, 7))
    )
    for h in histories():
        d = next(archive)
        assert d["project"] == h["project"]
        for k, e in enumerate(h["events"]):
            if e[0] in scenarios and scenarios[e[0]]["project"] == h["project"]:
                item = scenarios.pop(e[0])
                assert k == item["position"]
                g = search_inputs(item, d["changes"])
                r = base[e[0]]
                assert int(r["reserve_patch"]) == int(item["old"] in g["reserve"])
                yield r, g
    assert not scenarios and not list(archive)


def assemble():
    writes = rows("neighbor-registrations")
    registry = {(r["project"], r["id"], r["mode"]): r for r in writes}
    cases = {(r["id"], r["mode"]): r for r in rows("neighbor-calls")}
    found = {(r["id"], r["mode"]): r for r in records("neighbor-lists")}
    assert len(registry) == len(writes) == 8365 and len(cases) == len(found) == 1972
    for t, g in projections():
        name = t["project"]
        k = t["id"]
        j = int(t["prior"])
        for policy in ARMS:
            r, m = cases[k, policy], found[k, policy]
            assert r["older"] == m["older"] == t["older"]
            writer = registry.get((name, t["older"], policy))
            assert bool(writer) == (policy == "enriched" or t["offered"] == "1")
            o = dict(
                project=name,
                id=k,
                source=t["older"],
                period=t["period"],
                policy=policy,
                shared=int(not int(t["outside"])),
                used=int(t["fate"] in ("Q", "S")),
                days=int(t["days"]),
                opted=int(bool(writer)),
                proposed=int(bool(writer and int(writer["planned"]))),
                saved=int(bool(writer and int(writer["confirmed"]))),
                opportunity=int(t["read"]),
            )
            for x in PATHS:
                assert int(r[x + "_rank"]) == hit(m[x], j)
                assert int(r[x + "_distinct"]) == len(m[x])
                stages = {
                    label[len(x) + 1 :]: int(v)
                    for label, v in r.items()
                    if label.startswith(x + "_")
                }
                stages.update(hit=int(j in m[x]), five=int(j in m[x][:5]))
                assert (
                    stages["hit"] <= o["saved"]
                    and stages["direct"] <= stages["registered_here"] <= o["saved"]
                )
                o[x] = stages
            o["search"] = {z: contrast(m["all"], g[z], j) for z in SEARCH}
            o["search"]["git_primary"] = contrast(m["primary"], g["git"], j)
            assert o["search"]["git"]["git"] == int(t["git"])
            yield o


def totals(group):
    fields = ("opted", "proposed", "saved", "opportunity")
    out = dict(
        n=len(group),
        projects=len({r["project"] for r in group}),
        sources=len({r["source"] for r in group}),
    )
    out.update({k: sum(r[k] for r in group) for k in fields})
    for how in PATHS:
        data = [r[how] for r in group]
        v = {k: sum(s[k] for s in data) for k in data[0]} if data else {}
        v.pop("rank", None)
        v.update(
            active=sum(s["calls"] > 0 for s in data),
            any_return=sum(s["distinct"] > 0 for s in data),
            through_other=sum(s["hit"] > s["direct"] for s in data),
            off_address=sum(s["hit"] > s["registered_here"] for s in data),
            unreturned=sum(s["registered_here"] > s["hit"] for s in data),
            changed=sum(s["drift"] > 0 for s in data),
            unresolved=sum(s["broken"] > 0 for s in data),
            main_only=sum(s["sited"] == 0 and s["hit"] == 1 for s in data),
            limited=sum(min(s["distinct"], 5) for s in data),
            middle=median(s["distinct"] for s in data) if data else None,
        )
        out[how] = v
    out["added"] = sum(r["all"]["hit"] > r["primary"]["hit"] for r in group)
    out["five_gain"] = sum(r["all"]["five"] > r["primary"]["five"] for r in group)
    out["five_loss"] = sum(r["all"]["five"] < r["primary"]["five"] for r in group)
    out["versus_index"] = Counter(str(r["opportunity"]) + str(r["all"]["hit"]) for r in group)
    out["search"] = {}
    for k in (*SEARCH, "git_primary"):
        d = [r["search"][k] for r in group]
        if not d:
            continue
        x = {f: sum(t[f] for t in d) for f in d[0]}
        x["gains"] = sum(t["promote"] > t["git"] for t in d)
        x["losses"] = sum(t["promote"] < t["git"] for t in d)
        x["memory_only"] = x["either"] - x["git"]
        x["git_only"] = x["either"] - x["returned"]
        assert x["either"] == x["returned"] + x["git"] - x["both"]
        out["search"][k] = x
    return out


def analysis(values):
    return {
        name: totals([r for r in values if selected(r)])
        for name, selected in (
            ("all", lambda r: True),
            ("other", lambda r: r["project"] != "django/django"),
            ("separate", lambda r: not r["shared"]),
            ("together", lambda r: r["shared"]),
            ("used", lambda r: r["used"]),
            ("used_apart", lambda r: r["used"] and not r["shared"]),
            ("old", lambda r: r["days"] >= 365),
            ("recent", lambda r: r["days"] < 365),
            ("filed", lambda r: r["saved"]),
        )
    }


def registers(data):
    first = [r for r in data if r["mode"] == "forward"]
    denser = {(r["project"], r["id"]): r for r in data if r["mode"] == "enriched"}
    result = {}
    for k, part in (("forward", first), ("enriched", list(denser.values()))):
        out = dict(
            n=len(part),
            eligible=sum(int(r["eligible"]) > 0 for r in part),
            proposed=sum(int(r["planned"]) > 0 for r in part),
            confirmed=sum(int(r["confirmed"]) > 0 for r in part),
            retry=sum(int(r["retry"]) for r in part),
            calls=sum(int(r["calls"]) for r in part),
            blocked=sum(int(r["blocked"]) for r in part),
        )
        result[k] = out
    result["same"] = sum(
        all(r[f] == denser[r["project"], r["id"]][f] for f in ("confirmed", "adjusted", "retry"))
        for r in first
    )
    for k in ("full", "reduced"):
        result[k] = Counter(r[k + "_proposal"] + "/" + r[k + "_result"] for r in first)
    return result


def run(write):
    assert contrast([8], list(range(7)), 5)["promote"] == 1
    assert contrast([8], list(range(7)), 4)["promote"] == 0
    assert contrast([2, 8], list(range(5)), 8)["promote"] == 1
    assert contrast([], list(range(5)), 4)["promote"] == 1
    all_rows = list(assemble())
    assert len(all_rows) == 1972
    flat = []
    for r in all_rows:
        v = {k: x for k, x in r.items() if not isinstance(x, dict)}
        for name in PATHS:
            v.update({name + "_" + k: x for k, x in r[name].items()})
        for method, comparison in r["search"].items():
            v.update({method + "_" + k: x for k, x in comparison.items()})
        flat.append(v)
    table("neighbor-jobs", flat, write)
    result = dict(registry=registers(rows("neighbor-registrations")))
    for arm in ARMS:
        v = [r for r in all_rows if r["policy"] == arm]
        result[arm] = {
            k: analysis([r for r in v if k in ("both", r["period"])])
            for k in ("both", "past", "recent")
        }
        for period in ("past", "recent"):
            a = result[arm][period]["all"]
            print(
                arm,
                period,
                a["n"],
                a["opted"],
                a["saved"],
                a["primary"]["hit"],
                a["all"]["hit"],
                a["all"]["unchanged"],
            )
    check("neighbor-results.json", json.dumps(result, sort_keys=True, indent=2) + "\n", write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
