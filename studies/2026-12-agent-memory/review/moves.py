"""Check rename paths against literal touches, replay the line draws and count exposure."""

import argparse
import json
import re
from collections import Counter, defaultdict

if __package__:
    from .citation_frame import WEEK, YEAR_START, YEAR_STOP, histories, sha
    from .citation_history import limit, production
    from .threads import check, rows
else:
    from citation_frame import WEEK, YEAR_START, YEAR_STOP, histories, sha
    from citation_history import limit, production
    from threads import check, rows

REG = {"100644", "100755"}


def single(stem, m, mode, possible):
    v = m[mode]
    if not possible:
        assert v is None
        return
    assert v["start"] == min(possible, key=lambda j: sha(stem + str(j)))
    assert 1 <= v["at"] <= m["lengths"][1]
    assert re.fullmatch("[0-9a-f]{64}", v["digest"])
    assert 0 <= v["later"] <= m["lengths"][2]
    assert (v["later"] == 0) == (v["start"] in set(m["absent"]))


def selections(inv, m, s, t, x, y, z):
    selected = m["production"] and m["fate"] in ("edit", "delete") and x[1] in REG and y[3] in REG
    assert selected == ("read" in m) == ("sizes" in m)
    if not selected:
        assert "early" not in m and "risk" not in m
        return
    assert y[4] == z[2]
    sizes = m["sizes"]
    assert len(sizes) == (3 if m["fate"] == "edit" else 2)
    assert all(n >= 0 for n in sizes)
    if x[2] == y[4]:
        assert sizes[0] == sizes[1]
    assert m["read"] in ("name", "encoding", "binary", "size", "ok")
    problems = any(
        limit(p, [a, b, 0], [a, b, 0]) == "name" for p, a, b in [(s, x[1], x[2]), (t, y[3], y[4])]
    )
    if m["read"] == "name":
        assert problems
    elif m["read"] == "size":
        assert max(sizes) > 524288
    elif m["read"] == "ok":
        assert max(sizes) <= 524288 and not problems
    if m["read"] != "ok":
        assert "early" not in m and "risk" not in m
        return
    assert len(m["lengths"]) == 3 and all(0 <= n <= size for n, size in zip(m["lengths"], sizes))
    eligible, absent = m["eligible"], m["absent"]
    assert eligible == sorted(set(eligible)) and absent == sorted(set(absent))
    assert set(absent) <= set(eligible)
    assert not eligible or (min(eligible) > 0 and max(eligible) <= m["lengths"][0])
    assert len(eligible) <= m["lengths"][1]
    if len(sizes) == 2:
        assert m["lengths"][2] == 0 and absent == eligible
    stem = "|".join(["place", inv["project"], inv["events"][m["pos"]][0], s, t, ""])
    single(stem, m, "early", eligible)
    single(stem, m, "risk", absent)
    if eligible and m["early"]["later"] == 0:
        assert m["early"] == m["risk"]


def records():
    indexes = iter(histories())
    n = 0
    for panel in rows("moves-frame"):
        inv = next(indexes)
        name, events = inv["project"], inv["events"]
        assert panel["project"] == name and panel["tip"] == inv["tip"]
        names, logs = panel["names"], panel["history"]
        assert names == sorted(set(names)) and len(names) == len(logs)
        where = {}
        for p, log in enumerate(logs):
            assert log and sorted({t[0] for t in log}) == [t[0] for t in log]
            for j, row in enumerate(log):
                i, old, left, new, right, moved = row
                assert 0 <= i < len(events)
                assert all(re.fullmatch("[a-f0-9]{40}", s) for s in (left, right))
                assert (old == "000000") == (left == "0" * 40)
                assert (new == "000000") == (right == "0" * 40)
                assert not moved or new == "000000"
                if j:
                    assert log[j - 1][3:5] == [old, left]
                where[p, i] = row, log[j + 1] if j + 1 < len(log) else None
        prev = None
        marked = set()
        for j, m in enumerate(panel["moves"]):
            i, a, b = m["pos"], m["src"], m["dst"]
            source, dest = names[a], names[b]
            assert a != b and a >= 0 and b >= 0
            marked.update([a, b])
            assert not prev or (i, a, b) > prev
            prev = i, a, b
            rev, clock = events[i][:2]
            assert YEAR_START <= clock < YEAR_STOP and i > 0
            assert 50 <= m["similarity"] <= 100
            x, again = where[a, i]
            y, z = where[b, i]
            assert x[5] == dest and x[3] == y[1] == "000000"
            assert m["reuse"] == (again[0] if again else None)
            assert m["next"] == (z[0] if z else None)
            assert m["production"] == bool(production(source) and production(dest))
            if not z:
                fate = "untouched"
            elif z[5]:
                fate = "move"
            elif z[3] == "000000":
                fate = "delete"
            elif z[3] in REG and z[2] != z[4]:
                fate = "edit"
            else:
                fate = "other"
            assert m["fate"] == fate
            selections(inv, m, source, dest, x, y, z)
            row = dict(
                project=name,
                index=j,
                move=rev,
                clock=clock,
                base=events[i - 1][0],
                pos=i,
                source=source,
                destination=dest,
                score=m["similarity"],
                exact=x[2] == y[4],
                production=m["production"],
                fate=fate,
                reuse=m["reuse"],
                next=m["next"],
                read=m.get("read", "-"),
                early=m.get("early"),
                risk=m.get("risk"),
                old=x[2],
                current=y[4],
                removed=len(m.get("absent", [])),
                n=len(m.get("eligible", [])),
            )
            if z:
                k = z[0]
                row.update(
                    later=events[k][0],
                    parent=events[k - 1][0],
                    lag=events[k][1] - clock,
                    between=k - i - 1,
                    latest=z[4],
                    reused=bool(again and again[0] <= k),
                )
            yield row
        assert marked == set(range(len(names)))
        n += 1
    assert n == 78 and not list(indexes)


def scope(group):
    c = [x for x in group if x.get("lag", -1) >= WEEK]
    return dict(
        n=len(group),
        moves=len({r["move"] for r in group}),
        projects=len({r["project"] for r in group}),
        exact=sum(r["exact"] for r in group),
        similarity100=sum(r["score"] == 100 for r in group),
        fate=Counter(r["fate"] for r in group),
        before_week=sum(0 <= r.get("lag", -1) < WEEK for r in group),
        reversed=sum(r.get("lag", 0) < 0 for r in group),
        week=len(c),
        week_fate=Counter(r["fate"] for r in c),
        later=len({r["later"] for r in group if "later" in r}),
        reused=sum(r.get("reused", False) for r in group),
        eligibility=Counter(r["read"] for r in group),
        early=sum(bool(r["early"]) for r in group),
        risk=sum(bool(r["risk"]) for r in group),
        exposed=sum(bool(r["early"]) and not r["early"]["later"] for r in group),
        assignments=sum(r["n"] for r in group),
        removed=sum(r["removed"] for r in group),
    )


def report():
    warnings = {r["project"]: r["warning"] for r in rows("moves-frame") if r["warning"]}
    all_rows = list(records())
    production_rows = [r for r in all_rows if r["production"]]
    summary = dict(
        all=scope(all_rows), production=scope(production_rows), warnings=warnings, projects={}
    )
    by_project = defaultdict(list)
    for r in all_rows:
        by_project[r["project"]].append(r)
    for p in histories():
        summary["projects"][p["project"]] = scope(by_project[p["project"]])
    for fate in ("edit", "delete"):
        cases = [x for x in production_rows if x["fate"] == fate]
        summary[fate] = scope(cases)
        for mode in ("early", "risk"):
            available = [x for x in cases if x[mode]]
            summary[fate + "_" + mode] = scope(available)
            later = [x for x in available if x["lag"] >= WEEK]
            summary[fate + "_" + mode + "_week"] = scope(later)
    assert summary["all"]["n"] == 15832 and summary["production"]["n"] == 5304
    assert summary["edit_early_week"]["n"] == 2688 and summary["edit_risk_week"]["n"] == 2103
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    d = report()
    check("moves-inventory.json", json.dumps(d, sort_keys=True, indent=2) + "\n", a.write)
    for key in ["all", "production", "edit_early_week", "edit_risk_week", "delete_early_week"]:
        print(key, d[key])
