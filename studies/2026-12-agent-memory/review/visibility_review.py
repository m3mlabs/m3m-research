"""Date each transition and compare path-only review, lookup and the projected store."""

if __package__:
    from .citation_frame import histories, sha
    from .column_visibility import NEW, OLD, PROJECT
    from .verify import records
else:
    from citation_frame import histories, sha
    from column_visibility import NEW, OLD, PROJECT
    from verify import records

GEN = "sqlglot/generator.py"
EXP = "sqlglot/expressions/constraints.py"
LOC = "sqlglot/parsers/mysql.py"
DDL = "sqlglot/expressions/ddl.py"
BASE = "sqlglot/parser.py"
PRIOR = "sqlglot/expressions.py"
MYSQL = "tests/dialects/test_mysql.py"


def chain(events):
    (t,) = records("visibility-chain")
    assert (t["start"], t["end"]) == (OLD, NEW)
    assert t["history"] == sha("".join(r[0] + "\n" for r in events[OLD : NEW + 1]))
    assert t["generator"] == sorted(set(t["generator"])) and OLD < t["generator"][0]
    assert t["generator"][-1] == NEW and len(t["generator"]) == 203
    points = {}
    segments = {}
    prev = None
    state = None
    for r in t["runs"]:
        i = r["pos"]
        assert OLD <= i <= NEW and r["head"] == events[i][0]
        assert not points or max(points) < i
        new = r["endpoints"]
        assert new != prev and [v["path"] for v in new] == [PRIOR, GEN, BASE]
        next_state = tuple(v["resolution"] + ("+" if v["drifted"] else "") for v in new)
        if state != next_state:
            segments[i] = next_state
            state = next_state
        points[i] = prev = new
    assert len(points) == 311
    ok = "resolved"
    assert segments == {
        OLD: (ok, ok, ok),
        5622: (ok + "+", ok, ok),
        6574: ("missing", ok, ok),
        6676: ("missing", ok, "broken"),
    }
    assert [events[j][0][:8] for j in segments] == ["2ae7c621", "135f5fe0", "6fe108a8", "b155a295"]
    assert [sum(i < z < NEW for z in t["generator"]) for i in segments] == [202, 107, 36, 27]
    last = [points[max(k for k in points if k <= i)] for i in (NEW - 1, NEW)]
    return last, [(i, NEW - i, (events[NEW][1] - events[i][1]) // 86400) for i in segments]


def original():
    scheduled = next(
        p["rows"] for p in records("projected-advance-review") if p["project"] == PROJECT
    )
    item = next(q for q in scheduled if q["pos"] == NEW)
    assert item["available"] == 365 and OLD in item["pending"] and len(item["pending"]) == 338
    assert len(item["alerts"]) == 68 and all(a["pos"] in item["pending"] for a in item["alerts"])
    assert [a for a in item["alerts"] if a["pos"] == OLD] == [
        dict(pos=OLD, raised=True, total=3, unchanged=False, unresolved=2)
    ]
    return next(q["entry"] for q in scheduled if q["pos"] == OLD)


def verify():
    events = next(p["events"] for p in histories() if p["project"] == PROJECT)
    endings, steps = chain(events)
    first, second = records("visibility-routes")
    assert first == second and first["entry"] == original()
    entry = first["entry"]
    assert (
        entry["registered"]
        == entry["retry"]
        == [PRIOR + ":1705-1710", GEN + ":3293-3297", BASE + ":7118-7121"]
    )
    new = first["replacement"]
    assert new["tag"] == entry["tag"] and new["tried"] == [
        dict(accepted=True, sites=[DDL + ":242-244", GEN + ":3912-3916", BASE + ":8557-8560"])
    ]
    checks = records("visibility-distant")
    assert len(checks) == 8 and checks[:4] == checks[4:]
    for index, r in enumerate(first["observations"]):
        assert r["head"] == events[NEW - 1 + index][0]
        a, b = r["old"], r["current"]
        assert {v["name"] for v in r["added"]} == {LOC, EXP}
        assert (
            a["at"]
            == a["visible"]
            == r["original"]["at"]
            == r["original"]["visible"]
            == endings[index]
        )
        assert a["warning"] and r["original"]["warning"] and not b["warning"]
        assert b["at"] == b["visible"]
        assert all(v["resolution"] == "resolved" and not v["drifted"] for v in b["at"])
        assert b["at"][1] == a["at"][1]
        assert [(s["path"], s["start"], s["end"]) for s in b["at"]] == [
            (DDL, 242, 244),
            (GEN, 3912 + index, 3916 + index),
            (BASE, 8557, 8560),
        ]
        for order, v in enumerate([a, b]):
            assert v["lookup"] == {
                GEN: 1,
                LOC: 0,
                EXP: 0,
                f"{GEN}:{236 + index}": 0,
                f"{LOC}:{249 + index}": 0,
                f"{EXP}:{35 + index}": 0,
                f"{GEN}:{3914 + index}-{3916 + index}": 1,
                BASE + ":8557-8560": 1,
                DDL + ":243": order,
            }
            test = checks[index * 2 + order]
            assert (test["head"], test["mode"]) == (r["head"], ["old", "current"][order])
            assert test["distant"] == {GEN + ":1": 0, BASE + ":1": 1 - order, DDL + ":1": 0}
    parent, review = first["observations"]
    assert all(i["blob"] != j["blob"] for i, j in zip(parent["added"], review["added"]))
    old, current = [review[k]["ranges"] for k in ("old", "current")]
    assert old.keys() == current.keys() == {GEN, EXP, LOC, MYSQL, "all"}
    assert review["original"]["review"] == old["all"] and old["all"]["head"] == review["head"]
    assert len({r["head"] for r in old.values()}) == 5
    for k, v in old.items():
        assert v["head"] == current[k]["head"] and not current[k]["returned"]
        assert v["returned"] == (k in ("all", GEN))
        if v["returned"]:
            assert not v["unchanged"] and v["sides"] == endings[-1]
    return steps


if __name__ == "__main__":
    print("Visibility pointer. Position, steps and days before later review", verify())
