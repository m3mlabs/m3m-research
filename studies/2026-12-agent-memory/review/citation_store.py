"""Verify dated eligibility, confirmation, competing traffic and historical review returns."""

import argparse
import json
from collections import Counter

if __package__:
    from .citation_history import build, index_projects, read, sha
else:
    from citation_history import build, index_projects, read, sha

TEXT = "Release {slot} changed this code. Check the tests at {short} and verify whether the behavior still applies."
SKIPS = {"collision", "special_name", "embedded", "unsafe_link", "encoding"}


def screen(cal, sites, revs, panel):
    assert cal["project"] == panel["project"]
    sources = set(cal["sources"])
    readers = set(cal["reviews"])
    writers = sources | set(cal["traffic"])
    timeline = sorted(writers | readers | {i - 1 for i in readers})
    assert [e["pos"] for e in panel["rows"]] == timeline
    jobs = {}
    for e in panel["rows"]:
        i = e["pos"]
        assert (e["head"], e["parent"]) == (revs[i], revs[i - 1] if i else "")
        assert (e["write"], e["read"]) == (i in writers, i in readers)
        jobs[i] = e
        if e["tree"] != "checked":
            assert e["tree"] in SKIPS and "spans" not in e
            continue
        if not e["write"]:
            assert "spans" not in e
            continue
        valid = {p for p, _, new, ok in sites[i]["files"] if ok == "ok" and new[0] != "000000"}
        for p, why in e["omit"]:
            assert why in ("binary", "encoding")
            valid.remove(p)
        allowed = {cal["paths"][p] for p in valid}
        loc = e["spans"]
        assert (i or not loc) and min(e["blocks"], 8) == len(loc)
        assert loc == sorted(loc)
        previous = {}
        for name, a, b in loc:
            assert name in allowed and previous.get(name, 0) < a <= b
            previous[name] = b
    return jobs


def entry(project, t, registered):
    allowed = {name for name, _, _ in t["spans"]}
    slot = sha("release|" + project + "|" + t["head"])[:16]
    assert registered["slot"] == slot
    assert registered["tag"] == sha(TEXT.format(slot=slot, short=t["head"][:11]))
    proposals = [f"{name}:{a}-{b}" for name, a, b in t["spans"]]
    for step in ("first_oversize", "retry_oversize"):
        if step in registered:
            assert registered[step] > 65536 and "retry" in registered
            assert step == "first_oversize" or not registered["written"]
    assert proposals == registered["spans"] and proposals
    paths = set()
    trial = registered.get("retry", proposals)
    assert len(set(trial)) == len(trial) <= len(proposals)
    for span in trial:
        path, spec = span.rsplit(":", 1)
        first, last = map(int, spec.split("-"))
        assert path in allowed and 1 <= first <= last
        assert any(n == path and a - 8 <= first <= last <= b + 8 for n, a, b in t["spans"])
        paths.add(path)
    if registered["written"]:
        assert registered["registered"] == trial and paths
        assert isinstance(registered["adjusted"], int) and registered["adjusted"] >= 0
        return paths
    assert not registered["registered"] and "retry" in registered
    return set()


def stored(cal, sites, revs, inventory, panel):
    name = cal["project"]
    assert name == panel["project"]
    jobs = screen(cal, sites, revs, inventory)
    expect = [i for i, s in jobs.items() if s["read"] or s["write"]]
    assert expect == [s["pos"] for s in panel["rows"]]
    saved = {}
    anchors = {}
    triggers = {}
    for row in panel["rows"]:
        i = row["pos"]
        t = jobs[i]
        assert row["available"] == len(saved)
        checked = t["tree"] == "checked"
        if t["read"]:
            ready = checked and jobs[i - 1]["tree"] == "checked"
            assert ready == ("pending" in row) == ("alerts" in row)
            if ready:
                pending = row["pending"]
                active = [m["pos"] for m in row["alerts"]]
                assert pending == sorted(set(pending)) and active == sorted(set(active))
                assert set(pending + active) <= saved.keys()
                for m in row["alerts"]:
                    assert m["raised"] and type(m["unchanged"]) is bool
                    assert 0 <= m["unresolved"] <= m["total"] <= len(saved[m["pos"]]["registered"])
                    assert m["total"] > 0
            triggers[i] = row
        if t["write"] and checked and t["spans"]:
            paths = entry(name, t, row["entry"])
            if paths:
                anchors[i] = paths
                saved[i] = row["entry"]
        else:
            assert "entry" not in row
    return jobs, saved, anchors, triggers


def stores(pairs):
    screens = iter(read("screen"))
    results = iter(read("review"))
    for c, s, r in index_projects(pairs):
        info = stored(c, s, r, next(screens), next(results))
        yield c, s, r, *info
    assert not list(screens) and not list(results)


def report(pairs, preflight=False):
    status = {}
    if preflight:
        screened = iter(read("screen"))
        units = (
            (c, s, r, screen(c, s, r, next(screened)), {}, {}, {})
            for c, s, r in index_projects(pairs)
        )
    else:
        units = stores(pairs)
        oversize = {
            project["project"]: {
                row["pos"]
                for row in project["rows"]
                if {"first_oversize", "retry_oversize"}.intersection(row.get("entry", {}))
            }
            for project in read("review")
        }
    for cal, sites, _, jobs, saved, anchors, triggers in units:
        counts = Counter(e["tree"] for e in jobs.values())
        cited = set(cal["sources"])
        counts["offered"] = sum(e["write"] for e in jobs.values())
        counts["after"] = sum(e["read"] for e in jobs.values())
        for i, e in jobs.items():
            if e["read"]:
                counts["can_review"] += int(e["tree"] == jobs[i - 1]["tree"] == "checked")
            if e["write"]:
                role = "cited" if i in cited else "other"
                counts[role] += 1
                counts[role + "_safe"] += int(e["tree"] == "checked")
                counts[role + "_spans"] += int(bool(e.get("spans")))
                counts[role + "_blocks"] += e.get("blocks", 0)
                counts[role + "_omitted"] += len(e.get("omit", []))
                counts[role + "_capped"] += int(e.get("blocks", 0) > 8)
                counts[role + "_truncated_files"] += int(len(sites[i]["production"]) > 80)
                if not preflight:
                    counts[role + "_registered"] += int(i in saved)
                    counts[role + "_rescued"] += int("retry" in saved.get(i, {}))
                    counts[role + "_over"] += int(i in oversize[cal["project"]])
                    counts[role + "_sites"] += len(saved.get(i, {}).get("registered", []))
                    counts[role + "_paths"] += len(anchors.get(i, set()))
        for i, d in triggers.items():
            if "pending" not in d:
                continue
            counts["performed"] += 1
            counts["previous"] += d["available"]
            for kind, items in (
                ("pending", set(d["pending"])),
                ("returned", {v["pos"] for v in d["alerts"]}),
            ):
                counts[kind] += len(items)
                counts[kind + "_other"] += len(items - cited)
                counts[kind + "_any"] += int(bool(items))
            fresh = {v["pos"] for v in d["alerts"]} - set(d["pending"])
            counts["fresh"] += len(fresh)
            counts["fresh_other"] += len(fresh - cited)
            counts["fresh_any"] += int(bool(fresh))
        status[cal["project"]] = counts
    if preflight:
        assert not list(screened)
    total = sum(status.values(), Counter())
    assert total["offered"] == 4535 and total["cited"] == 1816 and total["after"] == 1430
    if not preflight:
        assert total["performed"] == total["can_review"]
    return dict(total=total, projects=status)


if __name__ == "__main__":
    from threads import check

    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--write", action="store_true")
    a.add_argument("--screen", action="store_true")
    args = a.parse_args()
    inventory = report(build()[1], args.screen)
    file = "citation-trees.json" if args.screen else "citation-store.json"
    check(file, json.dumps(inventory, sort_keys=True, indent=2) + "\n", args.write)
    print(inventory["total"])
