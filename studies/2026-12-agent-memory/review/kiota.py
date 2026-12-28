"""Verify Kiota source locations, version cutoffs, line histories and policy transitions."""

import json
import re

if __package__:
    from .citation_frame import PAPER, histories
    from .threads import rows
else:
    from citation_frame import PAPER, histories
    from threads import rows

START, MOVE, REVERSE, FILTER, TIP = 3454, 3604, 3673, 4192, 6302
SNAPS = (START, MOVE - 1, MOVE, REVERSE - 1, REVERSE, FILTER - 1, FILTER, TIP)
POINTS = ("comment", "operation", "test")
REGIMES = ("replace", "preserve", "filter")


def read(name):
    return json.loads((PAPER / ("kiota-" + name + ".json")).read_text(encoding="utf-8"))


def hexcheck(x, n=64):
    assert re.fullmatch("[0-9a-f]{" + str(n) + "}", x)


def messages(ex, frame, events):
    record = read("external")
    assert (
        ex["forms"] == record["terms"] == ["x-ms-primaryErrorMessage", "x-ms-primary-error-message"]
    )
    cited = record["messages"]
    assert len({v["url"] for v in cited}) == len(cited) == 27
    base = "https://github.com/microsoft/kiota/issues/"
    by = {n: [q for q in cited if q["url"].split("#")[0] == base + str(n)] for n in (3066, 3744)}
    assert [len(t) for t in by.values()] == [6, 21]
    assert [q["mentions"][0] for q in by[3066]] == [[], [], [], [1, 16], [1], []]
    assert all(r["mentions"] == [[], []] for r in by[3744])
    for v in cited:
        assert not v["mentions"][1] and v["created"] <= v["updated"] < ex["opening"]["opened"]
        assert v["lines"] <= v["chars"]
        hexcheck(v["sha256"])
    assert len(record["release"]) == 4
    for x in record["release"]:
        assert x["url"].startswith("https://github.com/microsoft/OpenAPI.NET/blob/1.6.14/src/")
        hexcheck(x["sha256"])
        hexcheck(x["blob"], 40)
        for segment in x["highlights"]:
            assert 1 <= segment["a"] <= segment["b"]
            hexcheck(segment["sha256"])
    assert record["release"][0]["highlights"][0]["a"] == 21
    pos = ex["opening"]["position"]
    assert pos == 3528 and frame[pos][0] == ex["opening"]["revision"]
    assert (
        max(v[1] for v in frame[: pos + 1])
        < ex["opening"]["opened"]
        <= events[10035]["at"]
        < frame[pos + 1][1]
    )
    assert events[10035]["url"] == base + "4893"
    assert events[10050]["url"] == base + "4893#issuecomment-2203864549"
    x = ex["terms"]
    for term, hits in x.items():
        assert all(v in hits["all"] for v in hits["word"])
        for _, k, sha in hits["all"]:
            assert k >= 1
            hexcheck(sha)
    assert [
        len(x[k]["all"])
        for k in [
            "AddPrimaryErrorMessage",
            "MessageProp",
            "PrimaryErrorMessage",
            "OpenApiPrimaryErrorMessageExtension",
            *ex["forms"],
        ]
    ] == [7, 6, 49, 8, 0, 0]
    assert not x["MessageProp"]["word"]
    assert len({row[0] for row in x["PrimaryErrorMessage"]["all"]}) == 18
    hit = "3e7a05b590217b27610881d763c57194950a21ac"
    assert hit in {v[0] for v in frame[:pos]}
    assert ex["commits"] == ex["messages"][ex["forms"][1]] == [hit]
    assert ex["messages"][ex["forms"][0]] == [] and hit in ex["messages"]["primary error message"]
    assert len(ex["sources"]) == 8
    for r in ex["sources"]:
        assert 1 <= r["first"] <= r["last"]
        hexcheck(r["sha"])
        hexcheck(r["excerpt"])


def stated(i):
    return REGIMES[(i >= REVERSE) + (i >= FILTER)]


def source_trace():
    a = read("history")
    events = {
        r["event"]: r for r in rows("intent-frame") if r["task"].startswith("microsoft__kiota-")
    }
    frame = next(p["events"] for p in histories() if p["project"] == "microsoft/kiota")
    assert len(frame) == TIP + 1
    messages(a["extension"], frame, events)
    earlier = a["response"]
    assert frame[START][0] == earlier["merged"]
    assert earlier["contributor"] == "f3d039d093cbf5a8e284bacabaceff966e8b9025"
    assert earlier["committed"] < frame[START][1]
    assert len(earlier["citations"]) == 4
    for n, row in enumerate(earlier["citations"], 9915):
        assert (row["url"], row["at"], row["sha"]) == (
            events[n]["url"],
            events[n]["at"],
            events[n]["raw"],
        )
        assert row["at"] <= frame[START][1]
    t = earlier["opening"]
    k = t["position"]
    assert k == 3556 and frame[k][0] == t["revision"]
    assert max(v[1] for v in frame[: k + 1]) < t["opened"] <= events[10070]["at"] < frame[k + 1][1]
    assert events[10070]["at"] < events[10071]["at"] < events[10072]["at"] < frame[MOVE][1]
    assert frame[MOVE][1] < events[10078]["at"] < events[10081]["at"] < frame[REVERSE][1]
    for index, pr in [(START, 4748), (MOVE, 5028), (REVERSE, 5118), (FILTER, 5842)]:
        assert frame[index][2] == [pr]
    info = a["trace"]
    used, wordings = set(), {}
    prev = START - 1
    sites = {}
    for oid, d in info["blobs"].items():
        hexcheck(oid, 40)
        hexcheck(d["sha"])
        for key, ns in d.items():
            if key == "wordings":
                for value in ns:
                    hexcheck(value)
            elif key not in ("lines", "sha"):
                assert sorted(set(ns)) == ns
                assert all(1 <= i <= d["lines"] for i in ns)
    for first, last, refs in info["spans"]:
        assert prev + 1 == first <= last
        prev = last
        used.update(set(refs) - {None})
        service, visitor, test = [info["blobs"].get(v, {}) for v in refs]
        assert len(service["comments"]) == len(service["wordings"]) == 1
        for index in range(first, last + 1):
            key = index >= MOVE
            assert wordings.setdefault(key, service["wordings"]) == service["wordings"]
            assert len(service["replace"]) == len(service["group"]) == int(index < MOVE)
            assert (
                len(visitor.get("replace", []))
                == len(visitor.get("group", []))
                == int(MOVE <= index < REVERSE)
            )
            assert len(visitor.get("clear", [])) == int(index >= REVERSE)
            assert len(service["errors"]) == len(service["drop"]) == int(index >= FILTER)
            assert len(test["single"]) == 2 * int(index < REVERSE)
            assert len(test["count"]) == 2 * int(index >= REVERSE)
            assert len(test["less"]) == 2 * int(index >= FILTER)
            assert not test["less"] or test["less"] == test["count"]
            if index in SNAPS:
                if index < MOVE:
                    path, line = 0, service["replace"][0]
                elif index < FILTER:
                    path, line = 1, visitor["replace" if index < REVERSE else "clear"][0]
                else:
                    path, line = 0, service["errors"][0]
                targets = [
                    (0, service["comments"][0]),
                    (path, line),
                    (2, (test["single"] or test["count"])[0]),
                ]
                loc = {k: [info["files"][i], n] for k, (i, n) in zip(POINTS, targets)}
                sites[index] = dict(
                    head=frame[index][0], parent=frame[index - 1][0], loc=loc, truth=stated(index)
                )
    assert wordings[False] != wordings[True] and prev == TIP
    assert used == set(info["blobs"])
    assert list(sites) == list(SNAPS)
    return sites


if __name__ == "__main__":
    x = source_trace()
    print(
        "Verified",
        TIP - START + 1,
        "mainline snapshots and",
        TIP - REVERSE,
        "changes after reversal.",
    )
    for i, s in x.items():
        print(i, s["head"][:10], s["truth"], [q[1] for q in s["loc"].values()])
