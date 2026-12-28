"""Keep three regressions separate across tagged Django releases and exact edits."""

import json
import re

if __package__:
    from .citation_frame import histories
    from .django_nulls import bits
    from .verify import records
else:
    from citation_frame import histories
    from django_nulls import bits
    from verify import records


TAGS = ["4.2", "5.1", "5.2", "5.2.1", "5.2.2", "5.2.3", "5.2.4", "6.0", "6.1"]
PINS = "879e5d587b 373cb3037f 9e7cc2b628 bc833e8883 9e2fe65967 15883bc669 c941d0deec 36b5f39d93 fe0a859f53".split()
LITERAL = "adc25a9a6696f7e2ab6181aabce3a23e027d6703"
WRITES = ("update", "bulk")


def datum(value, sql=False):
    return dict(
        count=1,
        missing=int(sql),
        read=value,
        raw=None if sql else json.dumps(value),
        storage="null" if sql else "text",
        warnings=[],
    )


def inspect(r):
    assert all(re.fullmatch("[a-f0-9]{64}", r[k]) for k in ("archive", "source", "run"))
    assert re.fullmatch("[a-f0-9]{40}", r["head"]) and r["files"] > 6000
    assert (r["source"] != r["run"]) == r["remove"]
    d = r["results"]
    assert (d["python"], d["sqlite"], d["asgiref"], d["sqlparse"]) == (
        "3.12.14",
        "3.53.1",
        "3.14.0",
        "0.5.3",
    )
    sql, encoded = datum(None, True), datum(None)
    assert d["dictionary"] == {k: datum({"key": "value"}) for k in WRITES}
    assert d["plain"]["update"] == sql and d["typed"]["update"] == encoded
    assert d["typed"]["bulk"] == d["plain"]["bulk"] and d["typed"]["bulk"] in (sql, encoded)
    match = datum({"key": "touched"})
    for method in ("typed", "literal"):
        if method not in d:
            continue
        q = d[method]
        assert q["empty"] == dict(datum({}), found=0)
        assert q["other"] == dict(datum({"key": "other"}), found=0)
        assert q["match"] in (dict(match, found=1), dict(datum({"key": None}), found=1))
        if method == "literal":
            assert q["match"] == dict(match, found=1)
            assert q["update"] == q["bulk"] == encoded
    return (
        int(d["plain"]["bulk"] == sql),
        int(d["typed"]["match"]["read"] == match["read"]),
        int("literal" in d),
    )


def verify():
    rows = records("django-release")
    assert len(rows) == 22 and len({r["head"] for r in rows}) == 18
    material = records("django-nulls")
    (stream,) = [r for r in histories() if r["project"] == "django/django"]
    events = [r[0] for r in stream["events"]]
    pivot = events.index(LITERAL)
    for i, r in enumerate(rows[:9]):
        assert r["head"].startswith(PINS[i])
        assert r["key"] == r["results"]["django"] == TAGS[i]
    assert [r["head"] for r in rows[15:17]] == events[pivot - 1 : pivot + 1]
    assert [r["remove"] for r in rows] == [False] * 18 + [True] * 4
    shape = [inspect(r) for r in rows]
    for a, b in zip([9, 10, 11, 12, 13, 14, 17], [0, 1, 4, 5, 6, 7, 8]):
        old = material[b]
        assert all(old[k] == rows[a][k] for k in ("source", "run", "files", "head", "archive"))
        assert bits(old)[1:] == "".join(str(x) for x in shape[a][:2])
    for a, b in enumerate([6, 7, 8, 17], start=18):
        r = rows[a]
        original = rows[b]
        assert all(r[k] == original[k] for k in ("key", "head", "source", "archive", "files"))
        assert all(r["results"][k] == v for k, v in original["results"].items() if k != "typed")
        assert all(
            r["results"]["typed"][k] == v
            for k, v in original["results"]["typed"].items()
            if k != "match"
        )
        assert shape[a] == (1, 0, shape[b][2]) and shape[b][1] == 1
    assert [i for i, x in enumerate(shape) if not x[0]] == [2, 3, 4, 10, 11]
    assert [i for i, x in enumerate(shape) if not x[1]] == [5, 12, 13, 18, 19, 20, 21]
    assert [i for i, x in enumerate(shape) if x[2]] == [8, 16, 17, 20, 21]
    return shape


if __name__ == "__main__":
    print("Plain SQL bulk, typed predicate, new literal", verify())
