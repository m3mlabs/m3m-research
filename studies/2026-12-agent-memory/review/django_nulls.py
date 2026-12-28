"""Check three Django test outcomes against independent SQLite probes, edits and Git."""

import re

if __package__:
    from .citation_frame import histories
    from .verify import records, rows
else:
    from citation_frame import histories
    from verify import records, rows

METHODS = (
    "test_filter_case_when",
    "test_json_field_sql_null",
    "test_update_jsonfield_case_when_key_is_null",
)


def bits(row):
    t = row["results"]
    assert (t["python"], t["sqlite"], t["sqlparse"]) == ("3.12.14", "3.53.1", "0.5.3")
    assert set(t["methods"]) == set(METHODS)
    assert all(re.fullmatch("[a-f0-9]{64}", row[s]) for s in ("source", "run", "archive"))
    assert set(METHODS) <= row["fixture"].keys()
    values = []
    for name in ("case", "when"):
        q = t["composite"][name]
        if q != "accepted":
            assert (
                q["error"] == "ValueError"
                and q["text"]
                == f"{name.title()} expression does not support composite primary keys."
            )
        values.append(int(q != "accepted"))
    assert values[0] == values[1]
    null = dict(storage="null", value=None, sql_null=1)
    assert t["expression"] == null and t["other"] == dict(updated=1, **null)
    assert t["none"] in (null, dict(storage="text", value="null", sql_null=0))
    assert t["match"] in (
        t["other"],
        dict(storage="text", value='{"key": "something"}', sql_null=0, updated=1),
    )
    independent = [values[0], t["none"]["sql_null"], int(t["match"] != t["other"])]
    tests = [int(not t["methods"][name]) for name in METHODS]
    assert tests == independent
    return "".join(map(str, tests))


def verify():
    material = records("django-nulls")
    (other,) = records("django-tip")
    assert len(material) == 17
    assert all(
        v["fixture"] == other["fixture"] and v["results"]["asgiref"] == "3.8.1" for v in material
    )
    assert other["results"]["asgiref"] == "3.14.0"
    assert dict(other, results=dict(other["results"], asgiref="3.8.1")) == material[8]
    tests = [bits(v) for v in material]
    assert tests[:9] == ["011"] + ["101"] * 4 + ["110"] * 2 + ["111"] * 2
    assert tests[9:] == ["101", "101", "111", "100", "110", "111", "011", "110"]
    assert [d["variant"] for d in material[9:]] == [
        "undo",
        "00",
        "01",
        "10",
        "11",
        "landing",
        "january",
        "remove",
    ]
    for i, r in enumerate(material):
        if i < 9:
            assert r["variant"] == "original" and r["source"] == r["run"]
        else:
            base = material[7 if i == 16 else 6]
            assert all(base[k] == r[k] for k in ("source", "head", "archive", "files"))
            assert r["run"] != r["source"]
    for i, j in ((9, 4), (14, 7), (16, 6)):
        assert material[i]["run"] == material[j]["run"]
    assert material[5]["source"] == material[6]["source"]

    (s,) = [r for r in histories() if r["project"] == "django/django"]
    revs = [v[0] for v in s["events"]]
    rank = [revs.index(t["head"]) for t in material[:9]]
    assert rank == sorted(rank) and rank[-1] == len(revs) - 1
    assert [rank[j] - rank[j - 1] for j in (1, 3, 5, 7)] == [1] * 4
    assert [rank[5] - rank[1], rank[7] - rank[5]] == [323, 22]
    table = rows("reserve-readings")
    for n, i, j in [(131, 1, 5), (280, 5, 7)]:
        row = table[n - 1]
        assert (row["earlier"], row["later"]) == (revs[rank[i]], revs[rank[j]])
    a, b = records("django-evidence")
    assert a["general"][0] == b["general"][1] == a["earlier"] == b["earlier"] == material[1]["head"]
    assert b["general"] == [material[5]["head"]] + a["general"]
    assert a["informed"] == b["informed"]
    assert [x[:10] for x in a["informed"]] == ["00c690efbc", "65246de7b1"]
    assert a["evidence"][:3] == b["evidence"][:3]
    for j, x in ((4, a), (6, b)):
        assert x["head"] == revs[rank[j]] and x["between"] == rank[j] - rank[1]
        assert all(revs.index(z) <= rank[j] for z in x["general"] + x["informed"])
        assert [v["start"] for v in x["evidence"][3:]] == [465, 304 if j == 6 else 0, 0]
    return tests


if __name__ == "__main__":
    print("Django composite / assignment / predicate", verify())
