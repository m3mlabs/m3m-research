"""Trace the known source through a list, a first choice and a reading of its content."""

import re
from collections import Counter

from .citations import date

DISPLAYS = ("excerpt", "note", "source", "both")
STORES = ("forward", "enriched")
ACTUAL = (
    "opted",
    "proposed",
    "saved",
    "primary_hit",
    "primary_calls",
    "primary_distinct",
    "extra_hit",
    "extra_calls",
    "all_hit",
    "all_rank",
    "all_distinct",
    "all_drift",
    "all_broken",
    "all_sited",
    "all_registered_here",
    "git_promote",
    "git_either",
    "git_new",
)


def trail(d, mode, inspected):
    r = {k: int(d[k]) for k in ACTUAL}
    assert r["all_hit"] == int(r["all_rank"] > 0) == max(r["primary_hit"], r["extra_hit"])
    assert r["all_hit"] <= r["saved"] <= r["proposed"] <= r["opted"]
    assert r["all_rank"] <= r["all_distinct"]
    if mode == "enriched":
        assert r["opted"] == 1
    assert inspected["source"] == d["source"]
    assert int(inspected["hit"]) == r["all_hit"] and int(inspected["saved"]) == r["saved"]
    checks = {
        k: int(inspected[k])
        for k in ("sites", "kept", "moved", "changed", "failed", "any_text", "whole", "here")
    }
    assert checks["sites"] == sum(checks[k] for k in ("kept", "moved", "changed", "failed"))
    if r["all_hit"]:
        assert checks["changed"] == r["all_drift"]
    r["passages"] = checks
    return r


def display(row, words, key):
    if row[key] == "":
        assert key == "late"
        return None
    position = int(row[key])
    if not position:
        assert row["git"] == "0"
        return dict(rank=0)
    assert words["reader_" + key] == str(position)
    a, b = (int(row[key + "_rank" + c]) for c in "01")
    for i, y in enumerate((a, b)):
        assert (y == 1) == (row[key + "_top" + str(i)] == row["older"])
    assert all(1 <= v <= 5 for v in (position, a, b))
    return dict(rank=position, first=a, reverse=b, words=int(words[key]))


def show(read, late=True, replay=True):
    extract = {r["later"]: r for r in read("statement-gaps")}
    visits = {r["id"]: r for r in read("file-routes")}
    original = {
        r["later"]: r for k in ("citation", "reserve", "advance") for r in read(k + "-readings")
    }
    remarks = {(r["head"], r["kind"]): r for r in read("slate-support")}
    words = {r["id"]: r for r in read("slate-lexical")}
    lookup = {(r["id"], r["policy"]): r for r in read("neighbor-jobs")} if replay else {}
    places = {(r["id"], r["policy"]): r for r in read("extra-places")} if replay else {}
    records = {(r["id"], r["policy"]): r for r in read("record-sides")} if replay else {}
    delay = {r["id"]: r for r in read("late-choices")} if late else {}
    newer = {r["id"]: r for r in read("late-lexical")} if late else {}
    assert len(original) == 2083 and len(remarks) == 1372
    result = []
    for s in read("slate-choices"):
        k = s["id"]
        project = s["project"]
        assert re.fullmatch(r"[\w.-]+/[\w.-]+", project)
        assert all(re.fullmatch(r"[a-f0-9]{40}", s[t]) for t in ("id", "older"))
        address, point, ref, lex = visits.pop(k), extract.pop(k), original[k], words.pop(k)
        assert all(z["project"] == project for z in (address, point, ref, lex))
        assert point["earlier"] == ref["earlier"] == s["older"] == lex["older"] == address["older"]
        assert address["fate"] == s["fate"] == point["fate_code"]
        assert s["index"] == ref["index"] and s["original"] == point["rank"]
        fields = {
            name: int(address[name])
            for name in (
                "active",
                "steady",
                "shared",
                "edit",
                "offered",
                "base",
                "five",
                "read",
                "patch",
                "reserve_patch",
                "base_rank",
                "read_rank",
                "five_rank",
            )
        }
        x = dict(
            id=k[:10],
            project=project,
            older=s["older"],
            later=k,
            day=date(ref["date"]),
            start=date(ref["old_date"]),
            days=int(s["days"]),
            span=int(ref["intervening"]),
            category=ref["category"],
            earlier=point["origin_note"],
            origin=s["origin_code"],
            fate=s["fate"],
            laterPoint=point["fate_note"],
            link=ref["explanation"],
            period=s["period"],
            order=int(s["original"]),
            git=int(s["git"]),
            **fields,
        )
        assert bool(x["git"]) == bool(int(address["git"])) == (0 < x["order"] <= 5)
        assert bool(x["shared"]) != bool(int(address["outside"]))
        x["scores"] = {name: display(s, lex, name) for name in DISPLAYS}
        if late:
            last = delay.pop(k)
            assert last["older"] == s["older"] and all(last[h] == s[h] for h in DISPLAYS)
            x["scores"]["late"] = display(last, newer.pop(k), "late")
        if s["mark_note"]:
            x["support"] = {}
            for t in ("header", "excerpt", "note", "source"):
                d = remarks[s["older"], t]
                assert d["mark"] == s["mark_" + t] and d["origin_note"] == x["earlier"]
                x["support"][t] = dict(
                    mark=d["mark"],
                    conflict=int(d["opposed"]),
                    risk=int(d["distortion"]),
                    why=d["justification"],
                )
        assert ("support" in x) == bool(x["git"] and x["origin"] in ("G", "R"))
        if replay:
            x["lookup"] = {}
            for mode in STORES:
                d = lookup.pop((k, mode))
                assert d["source"] == s["older"] and d["project"] == project
                x["lookup"][mode] = trail(d, mode, records.pop((k, mode)))
                t = places.pop((k, mode))
                assert all(t[k] == d[k] for k in ("id", "project", "source", "period"))
                assert int(t["base"]) == bool(x["git"]) and t["all_slots"] == d["git_new"]
                x["lookup"][mode]["places"] = {
                    name: int(t[name])
                    for name in (
                        "git",
                        "pool",
                        "all_recent",
                        "all_prioritized",
                        "primary_prioritized",
                    )
                }
            assert x["lookup"]["forward"]["opted"] == x["offered"]
        result.append(x)
    assert not (extract or visits or lookup or places or records or delay or words or newer)
    assert len(result) == len({x["id"] for x in result}) == 986
    assert Counter(x["period"] for x in result) == dict(past=739, recent=247)
    assert sum(x["scores"]["note"]["rank"] == 1 for x in result) == 412
    assert sum(x["fate"] in ("S", "Q") for x in result) == 197
    return dict(
        replay=replay,
        late=late,
        jobs=sorted(result, key=lambda x: (x["project"], x["day"], x["id"])),
    )
