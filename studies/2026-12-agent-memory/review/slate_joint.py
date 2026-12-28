"""Separate pointing to a cited change from displaying the earlier statement."""

import argparse
import json
from collections import Counter

if __package__:
    from .slate_checks import validate
    from .slate_design import ARMS
    from .slate_results import PAIRS, cases
    from .slate_support import KINDS, ratings
    from .threads import check
else:
    from slate_checks import validate
    from slate_design import ARMS
    from slate_results import PAIRS, cases
    from slate_support import KINDS, ratings
    from threads import check


def key(r, arm):
    if "mark_note" not in r:
        return "-"
    if arm == "both":
        x, y = [r["mark_" + k] for k in ("source", "note")]
        return next(c for c in "DCPUN" if c in (x, y))
    return r["mark_" + arm]


def first(r, arm):
    return r["git" if arm == "header" else arm] == 1


def levels(r, arm):
    if not r["git"]:
        return "-"
    return ("Y" if first(r, arm) else "n") + key(r, arm)


def describe(group):
    out = dict(
        n=len(group),
        claims=sum(r["origin_code"] in "RG" for r in group),
        active=sum("mark_note" in r for r in group),
        sources=len({r["older"] for r in group if "mark_note" in r}),
    )
    for arm in (*KINDS, "both"):
        out[arm] = dict(
            chosen=sum(first(r, arm) for r in group),
            present=sum(key(r, arm) == "D" for r in group),
            joint=sum(first(r, arm) and key(r, arm) == "D" for r in group),
            generous=sum(first(r, arm) and key(r, arm) in "DP" for r in group),
            when_header_absent=sum(key(r, arm) == "D" and key(r, "header") != "D" for r in group),
            selected_beyond_header=sum(
                first(r, arm) and key(r, arm) == "D" and key(r, "header") != "D" for r in group
            ),
            counts=Counter(levels(r, arm) for r in group),
        )
    for a, b in [*PAIRS, ("source", "note"), ("header", "note")]:
        out[a + "_" + b] = Counter(levels(r, a) + "/" + levels(r, b) for r in group)
    out["errors"] = sum(r.get("distort_note", 0) for r in group)
    out["selected_errors"] = sum(r.get("distort_note", 0) * first(r, "note") for r in group)
    out["combined_conflict"] = sum(
        int(
            {key(r, "source"), key(r, "note")} == {"C", "D"}
            or r.get("opposed_source")
            or r.get("opposed_note")
            or 0
        )
        for r in group
    )
    return out


def theme(rows):
    used = [r for r in rows if r["fate"] in "SQ"]
    active = [r for r in rows if r["origin_code"] in "RG" and r["git"]]
    firsts = {}
    for r in sorted(active, key=lambda r: r["pos"]):
        firsts.setdefault(r["older"], r)
    return dict(
        all=describe(rows),
        reachable=describe(active),
        first_encounter=describe(list(firsts.values())),
        used=describe(used),
        reason=describe([r for r in rows if r["origin_code"] == "R"]),
        goal=describe([r for r in rows if r["origin_code"] == "G"]),
        sustained=describe([r for r in rows if r["fate"] == "S"]),
        qualified=describe([r for r in rows if r["fate"] == "Q"]),
        outside_django=describe([r for r in used if r["project"] != "django/django"]),
    )


def result(rows):
    out = {k: theme([r for r in rows if r["period"] == k]) for k in ("past", "recent")}
    out["coverage"] = theme(rows)
    return out


def run(write):
    log = validate()[0]
    _, _, first, second = ratings()
    a = result(list(cases(log, first)))
    b = result(list(cases(log, {**first, **second})))
    assert a["coverage"]["used"]["n"] == 197
    assert a["coverage"]["used"]["active"] == 128
    assert a["coverage"]["reachable"]["sources"] == 343
    for group in ("past", "recent", "coverage"):
        for section, panel in a[group].items():
            for k in ARMS:
                assert panel[k]["chosen"] == b[group][section][k]["chosen"]
    check(
        "slate-joint.json",
        json.dumps(dict(main=a, repeat=b), sort_keys=True, indent=2) + "\n",
        write,
    )
    for group in ("past", "recent"):
        j = a[group]["used"]
        print(
            group,
            j["n"],
            j["active"],
            {k: (j[k]["present"], j[k]["chosen"], j[k]["joint"]) for k in (*KINDS, "both")},
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
