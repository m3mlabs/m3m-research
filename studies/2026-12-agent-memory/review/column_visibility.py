"""Check registrations, parse shapes, round trips and published tests against the dated record."""

import re

if __package__:
    from .citation_frame import histories
    from .verify import records, rows
else:
    from citation_frame import histories
    from verify import records, rows

PROJECT = "tobymao/sqlglot"
OLD, NEW = 4643, 6969
DIALECTS = {"mysql", "default", "oracle", "postgres", "sqlite", "tsql"}
CASES = {
    "hide": "ALTER TABLE t ALTER COLUMN c SET INVISIBLE",
    "show": "ALTER TABLE t ALTER COLUMN c SET VISIBLE",
    "create": "CREATE TABLE foo (a INT INVISIBLE)",
    "add": "ALTER TABLE t ADD COLUMN c INT INVISIBLE",
    "control": "CREATE TABLE foo (a INT UNSIGNED ZEROFILL)",
}
DDL = "test_ddl"
EXTRA = "test_invisible_column"


def test_result(report, index):
    assert set(report) == ({DDL} if index < 3 else {DDL, EXTRA})
    for name, r in report.items():
        assert not r["failures"] and not r["skips"]
        if index in (6, 8):
            (error,) = r["errors"]
            assert "INVISIBLE" in error and "CREATE TABLE" in error
        elif index in (3, 5) and name == EXTRA:
            (error,) = r["errors"]
            assert "TypeError" in error and "assertIsInstance" in error and "'cls'" in error
        else:
            assert not r["errors"]


def panel(report, index):
    test_result(report["tests"], index)
    assert report["python"] == "3.12.14" and report["outputs"].keys() == DIALECTS
    typed = 0
    for language, obs in report["outputs"].items():
        local = language == "mysql"
        registered = index in (5, 7) or (local and index in (3, 4, 9))
        assert obs["registered"] == registered
        assert obs["results"].keys() == CASES.keys()
        for name, r in obs["results"].items():
            target = (
                registered
                if name in ("create", "add")
                else index >= 2 and local
                if name == "control"
                else index > 0
            )
            if "error" in r:
                assert not target and name in ("create", "control") and r == {"error": "ParseError"}
                continue
            assert r["typed"] == target and r["exact"] == (r["emitted"] == CASES[name])
            if target:
                assert r["node"] == ("Create" if name in ("create", "control") else "Alter")
                if local or name in ("hide", "show"):
                    assert r["exact"]
                typed += 1
            elif name == "add":
                assert r["node"] == "Command" and r["exact"]
            else:
                assert index == 0 and name in ("hide", "show")
    return typed


def provenance(changes, evidence):
    t = next(p["events"] for p in histories() if p["project"] == PROJECT)
    chain = [v[0] for v in t]
    assert [chain.index(r["head"]) for r in changes] == [
        OLD - 1,
        OLD,
        NEW - 1,
        NEW,
        NEW + 1,
        NEW,
        NEW,
        NEW + 1,
        NEW + 1,
        NEW,
    ]
    assert [t[i][2] for i in (OLD, NEW, NEW + 1)] == [[4809], [7510], [7513]]
    assert evidence["steps"] == NEW - OLD and evidence["parent"] == chain[NEW - 1]
    assert evidence["times"] == {chain[i]: t[i][1] for i in (OLD, NEW, NEW + 1)}
    assert t[NEW + 1][1] - t[NEW][1] == 3553 and (t[NEW][1] - t[OLD][1]) // 86400 == 413
    hits = evidence["hits"]
    assert len(hits["message"]) == 3 and len(hits["line"]) == 4
    assert hits["message"][0] == hits["line"][1] == chain[OLD]
    assert not evidence["reference"]
    assert all(chain.index(h) < NEW for seq in hits.values() for h in seq)
    (gap,) = [r for r in rows("statement-gaps") if r["later"] == chain[NEW]]
    assert gap["earlier"] == chain[OLD] and gap["rank"] == "60" and gap["direct"] == "0"
    assert gap["twenty"] == gap["across"] == gap["generous"] == "0"
    full, part = [r for r in rows("statement-routes") if r["later"] == chain[NEW]]
    assert full["unknown"] == part["repeat"] == "1" and full["checked"] == part["fresh"] == "0"
    assert [int(part[k]) for k in ("prior", "pending_n", "raised_n", "fresh_n", "raised_up")] == [
        365,
        338,
        68,
        0,
        5,
    ]


def verify():
    (evidence,) = records("column-evidence")
    all_runs = records("column-replays")
    assert len(all_runs) == 20 and all_runs[:10] == all_runs[10:]
    trials = all_runs[:10]
    provenance(trials, evidence)
    assert [t["change"] for t in trials] == ["published"] * 5 + ["shared", "omit"] * 2 + ["tests"]
    ordered = []
    for i, trial in enumerate(trials):
        assert all(re.fullmatch("[0-9a-f]{64}", trial[k]) for k in ("archive", "library", "tests"))
        assert trial["files"] == (76 if i < 2 else 177)
        ordered.append(panel(trial["result"], i))
    for key, expected in [
        ("archive", "abcde ddee d"),
        ("tests", "abcde ddee e"),
        ("library", "abcdd efef d"),
        ("result", "abcde fghg e"),
    ]:
        if key == "result":
            assert trials[9][key] == trials[4][key] and trials[6][key] == trials[8][key]
            for a, b in ((3, 4), (5, 7), (2, 6)):
                assert trials[a][key]["outputs"] == trials[b][key]["outputs"]
        seq = [str(t[key]) for t in trials]
        assert "".join(
            chr(97 + list(dict.fromkeys(seq)).index(x)) for x in seq
        ) == expected.replace(" ", "")
    assert ordered == [0, 12, 13, 15, 15, 25, 13, 25, 13, 15]
    return ordered


if __name__ == "__main__":
    print("SQLGlot structured parses out of thirty", verify())
