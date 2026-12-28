"""File opportunities, link volume and distinct kinds of missed references."""

import argparse
import json
from collections import Counter, defaultdict
from statistics import median

from other_files import PLANS
from threads import check
from verify import records, rows

METHODS = ("git", "history", "nearby", "text", "patch", "wide", "union")


def panel(group):
    d = dict(
        n=len(group),
        projects=len({r["project"] for r in group}),
        sources=len({(r["project"], r["older"]) for r in group}),
    )
    for k in (
        "seen",
        "active",
        "steady",
        "base",
        "one",
        "five",
        "read",
        "offered",
        "base_paths",
        "neighbors",
        "review_extra",
    ):
        d[k] = sum(bool(r[k]) for r in group)
    assert d["seen"] >= d["active"] >= d["steady"] >= d["five"] >= d["one"] >= d["base"]
    d.update(
        empty=sum(r["absent"] for r in group),
        first_later=sum(1 for r in group if not r["seen"] and r["edit"]),
        inactive=d["seen"] - d["active"],
        interrupted=d["active"] - d["steady"],
        outside=sum(r["outside"] for r in group),
        saved_stable=sum(int(r["steady"] > 0 and r["offered"]) for r in group),
        saved_neighbor=sum(int(r["five"] > r["base"] and r["offered"]) for r in group),
        saved_read=sum(int(r["read"] > r["base"] and r["offered"]) for r in group),
        neither=sum(int(not (r["read"] or r["five"])) for r in group),
        read_more=sum(int(r["read"] > r["five"]) for r in group),
        write_more=sum(int(r["read"] < r["five"]) for r in group),
    )
    assert d["n"] == d["empty"] + d["first_later"] + d["inactive"] + d["interrupted"] + d["steady"]
    assert d["read"] >= d["base"]
    for k in METHODS:
        counts = [r[k + "_count"] for r in group]
        d[k] = dict(
            hit=sum(r[k] for r in group),
            gain=sum(1 for r in group if r[k] > r["git"]),
            loss=sum(1 for r in group if r[k] < r["git"]),
            volume=sum(counts),
            middle=median(counts) if counts else None,
        )
    for k in ("reserve_patch", "reserve_file"):
        d[k] = dict(
            hit=sum(r[k] for r in group),
            gain=sum(1 for r in group if r[k] > r["git"]),
            loss=sum(1 for r in group if r[k] < r["git"]),
            append=sum(r[k + "_append"] for r in group),
            changed=sum(r[k + "_replace"] for r in group),
        )
        assert d[k]["append"] == d["git"]["hit"] + d[k]["gain"] == d[k]["hit"] + d[k]["loss"]
    d["file_then_patch"] = Counter(
        str(r["reserve_file"]) + str(r["reserve_patch"]) for r in group if not r["git"]
    )
    for k in PLANS:
        landing = [r for r in group if r[k + "_rank"]]
        assert len(landing) == sum(r[k] * r["offered"] for r in group)
        d[k + "_filed"] = dict(
            target=len(landing),
            five=sum(r[k + "_rank"] <= 5 for r in landing),
            repeated=sum(r["git"] for r in landing),
            unique=sum(1 - r["git"] for r in landing),
            total=sum(r[k + "_count"] for r in group),
            spill=sum(r[k + "_more"] for r in group),
            joined=sum(r[k + "_all"] for r in group),
            ideal_unique=sum(r[k] and not r["git"] for r in group),
        )
    return d


def parts(data):
    return {
        name: panel([r for r in data if pred(r)])
        for name, pred in (
            ("all", lambda r: True),
            ("other", lambda r: r["project"] != "django/django"),
            ("separate", lambda r: r["outside"]),
            ("shared", lambda r: not r["outside"]),
            ("used", lambda r: r["fate"] in ("Q", "S")),
            ("used_separate", lambda r: r["fate"] in ("Q", "S") and r["outside"]),
            ("outside_separate", lambda r: r["project"] != "django/django" and r["outside"]),
            ("crossed", lambda r: r["kind"] == "K"),
            ("repair", lambda r: r["kind"] == "F"),
            ("revision", lambda r: r["kind"] == "C"),
            ("older", lambda r: r["days"] >= 365),
            ("younger", lambda r: r["days"] < 365),
        )
    }


def distribution(values):
    n = len(values)
    assert n
    v = sorted(values)
    return dict(
        n=n,
        total=sum(v),
        nonempty=sum(x > 0 for x in v),
        middle=median(v),
        p90=v[(n * 90 + 99) // 100 - 1],
        p99=v[(n * 99 + 99) // 100 - 1],
        peak=v[-1],
        limited=sum(min(x, 5) for x in v),
    )


def volume(data, filing):
    out = {}
    if filing:
        for name in ("base", "one", "five", "read"):
            cap = {"base": 0, "one": 1, "five": 5, "read": 0}[name]
            out[name] = distribution([int(r["base"]) + min(int(r["extra"]), cap) for r in data])
        out["neighbors"] = distribution([int(r["extra"]) for r in data])
    else:
        for name in (*PLANS, "neighbors"):
            out[name] = distribution([int(r[name]) for r in data])
            if name not in ("base", "neighbors"):
                out[name]["additional"] = sum(int(r[name]) > int(r["base"]) for r in data)
    return out


def run(write):
    remove = {"project", "period", "id", "older", "kind", "origin", "fate"}
    data = [{k: (v if k in remove else int(v)) for k, v in r.items()} for r in rows("file-routes")]
    logs = rows("file-volumes")
    links = rows("file-suggestions")
    evidence = records("file-routes")
    assert len(data) == len(evidence) == 986 and len(logs) == 23979 and len(links) == 5139
    projects = defaultdict(list)
    for t in logs:
        assert int(t["base"]) <= int(t["one"]) <= int(t["five"])
        assert int(t["base"]) <= int(t["read"])
        projects[t["project"]].append(t)
    for r, e in zip(data, evidence):
        assert e["id"] == r["id"] and e["position"] == r["pos"] and e["old"] == r["prior"]
        for k in PLANS:
            seq = e["returns"][k]
            assert seq == sorted(set(seq), reverse=True) and all(n < e["position"] for n in seq)
            assert r[k + "_rank"] == (seq.index(e["old"]) + 1 if e["old"] in seq else 0)
        assert r["steady"] == len(e["stable"]) and r["active"] == len(e["available"])
    all_cases = parts(data)
    assert all_cases["separate"]["n"] == 199 and all_cases["separate"]["git"]["hit"] == 4
    groups = {}
    for k, n in (("past", 739), ("recent", 247)):
        group = [r for r in data if r["period"] == k]
        assert len(group) == n
        groups[k] = parts(group)
        a = groups[k]["separate"]
        print(
            k,
            a["n"],
            "possible",
            a["active"],
            "stable",
            a["steady"],
            "write",
            a["five"],
            "read",
            a["read"],
        )
    out = dict(
        **groups,
        full=all_cases,
        volumes=volume(logs, False),
        filing=volume(links, True),
        traffic_by_project={name: volume(batch, False) for name, batch in projects.items()},
    )
    check("file-summary.json", json.dumps(out, sort_keys=True, indent=2) + "\n", write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
