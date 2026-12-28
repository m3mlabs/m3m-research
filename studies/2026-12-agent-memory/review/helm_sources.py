"""Check the published Helm chronology, statement markers and Git search receipts."""

import re
from collections import Counter
from datetime import datetime

if __package__:
    from .helm_lint import FIX, charts
    from .verify import records
else:
    from helm_lint import FIX, charts
    from verify import records


def valid(tag):
    assert re.fullmatch("[0-9a-f]{64}", tag)


def time(utc):
    return datetime.strptime(utc, "%Y-%m-%dT%H:%M:%SZ")


def account(ids, when):
    docs = records("helm-discussion")
    assert len(docs) == 129 and len({d["url"] for d in docs}) == 129
    assert Counter(d["number"] for d in docs) == {
        8033: 39,
        11586: 8,
        31015: 28,
        31019: 12,
        31074: 3,
        32206: 4,
        32208: 9,
        33021: 26,
    }
    assert sum(d["bytes"] == 0 for d in docs) == 14
    main = {}
    reply = {}
    touched = {2: 11586, 10: 31015, 12: 31019, 13: 31074, 17: 33021}
    for d in docs:
        valid(d["sha256"])
        n = d["number"]
        start = time(d["created"])
        if d["updated"]:
            assert time(d["updated"]) >= start
        p = "issues" if n in (8033, 32206) else "pull"
        base = f"https://github.com/helm/helm/{p}/{n}"
        if d["url"] == base:
            main[n] = d
        else:
            assert d["url"].startswith(base + "#") and start >= time(main[n]["created"])
            key = d["url"].split("#")[1]
            reply[key] = d
    # 11586 is the merged commit (2), distinct from its development head (1).
    assert main[11586]["proposed"] == ids[1]
    for k, n in touched.items():
        assert main[n]["landed"] == ids[k]
        assert abs((time(main[n]["merged_at"]) - when[k]).total_seconds()) <= 1
    assert main[31019]["proposed"] == ids[9]
    assert (
        main[32208]["proposed"] == ids[15]
        and main[32208]["merged_at"] is main[32208]["landed"] is None
    )
    assert (
        time(main[8033]["created"])
        < time(reply["issuecomment-622424403"]["created"])
        < time(reply["issuecomment-1058952668"]["created"])
        < time(reply["issuecomment-1126175935"]["created"])
        < time(main[11586]["created"])
        < when[1]
    )
    assert "schema" in reply["issuecomment-1058952668"]["words"]
    assert (
        "--strict" in reply["issuecomment-622424403"]["words"]
        and "--strict" in reply["issuecomment-1126175935"]["words"]
    )
    discussion = [d for d in docs if d["number"] == 31019]
    assert sum(d["bytes"] > 0 for d in discussion) == 8
    assert not {k for d in discussion for k in d["words"]} & {
        "--strict",
        "8033",
        "11586",
        "load",
        "schema",
        "CI",
    }

    def field(key):
        return time(reply[key]["updated"] or reply[key]["created"])

    assert (
        when[4]
        < time(main[31019]["created"])
        < field("discussion_r2187994497")
        < field("discussion_r2190606659")
        < when[8]
        < field("discussion_r2191430496")
        < when[9]
        < field("discussion_r2202723745")
        < when[10]
    )
    assert {"warning", "umbrella"} <= set(reply["discussion_r2202723745"]["words"])
    assert when[10] < when[12] < time(main[31074]["created"]) < when[13]
    assert (
        when[13]
        < time(main[32206]["created"])
        < when[14]
        < when[15]
        < time(main[32208]["created"])
        < field("issuecomment-6726999689")
        < time(main[33021]["created"])
    )
    assert (
        time(main[33021]["created"])
        < field("issuecomment-7561187363")
        < field("discussion_r4871322105")
        < field("issuecomment-7585069699")
        < field("pullrequestreview-6287311055")
        < when[17]
    )
    assert {"8033", "11586", "31019", "--strict"} <= set(main[32206]["words"])
    assert {"8033", "11586", "31019", "--strict", "schema"} <= set(
        reply["pullrequestreview-6287311055"]["words"]
    )


def searches(doc, ids):
    assert [(x["head"], x["mode"]) for x in doc["search"]] == [
        (ids[i], k) for i in (3, 11) for k in ("default", "main")
    ]
    for r in doc["search"]:
        main = r["mode"] == "main"
        prior = r["focus"]
        assert prior == ids[2 if main else 1]
        assert r["sites"]["implementation"] == [prior] * 4
        assert prior not in r["sites"]["call"]
        assert [i for i, x in enumerate(r["sites"]["test"]) if x == prior] == [0, 4, 5]
        ranks = {
            "file": (13 if main else 16) + int(r["head"] == ids[11]),
            "action": 3,
            "by_condition": 1,
            "by_error": 1,
            "by_subject": 1 if main else 3,
            "by_function": None,
            "by_flag": None if main else 1,
            "by_number": None if main else 1,
            "by_description": None if main else 1,
        }
        assert ranks.keys() == r["queries"].keys()
        for k, x in r["queries"].items():
            valid(x["receipt"])
            assert x["position"] == ranks[k]
            assert len(x["first"]) == min(20, x["total"])
            if ranks[k]:
                assert x["first"][ranks[k] - 1] == prior
            else:
                assert prior not in x["first"]
    assert len(doc["locations"]) == 13
    for item in doc["locations"]:
        valid(item["digest"])
        assert item["head"] in ids and re.fullmatch("[a-f0-9]{40}", item["oid"])
    assert "8033" in doc["locations"][-1]["tokens"]


def examine():
    (doc,) = records("helm-search")
    assert (
        doc["length"] == 5482
        and doc["patch"] == "78d907c897fb34afaa95db050527eddd886b12cf82b890900d81b2b63cabf901"
    )
    builds = charts()
    c = doc["commits"]
    ids = [e["head"] for e in c]
    when = [time(e["time"]) for e in c]
    assert len(set(ids)) == len(ids) == 18
    assert [ids[i] for i in (0, 2, 3, 4, 6, 8, 9, 11, 12, 14, 15, 16, 17)] == [
        builds[i]["head"] for i in (0, 1, 9, 10, 11, 12, 13, 2, 3, 14, 15, 4, 5)
    ]
    for e in c:
        valid(e["sha256"])
    assert c[2]["parents"] == ids[:2] and c[12]["parents"] == [ids[11], ids[9]]
    assert set(c[1]["words"]) == {"8033", "--strict", "warning", "CI", "directory"}
    assert set(c[2]["words"]) == {"11586", "warning", "directory"}
    assert ids[13] == FIX
    for i in (4, 5, 6, 7, 8, 9, 12, 13, 15, 17):
        assert c[i]["parents"][0] == ids[i - 1]
    account(ids, when)
    searches(doc, ids)


if __name__ == "__main__":
    examine()
    print("Helm chronology, 129 public discussion entries, four searches of nine types")
