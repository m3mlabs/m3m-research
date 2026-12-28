"""Check the order of the old rule, its citation and two separate repairs."""

import re
from collections import Counter
from datetime import datetime, timezone

if __package__:
    from .citation_frame import histories
    from .verify import records
else:
    from citation_frame import histories
    from verify import records


def instant(v):
    return int(datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def verify():
    rows = records("django-discussion")
    assert len({r["url"] for r in rows}) == len(rows) == 292
    assert Counter(r["number"] for r in rows) == {
        3825: 55,
        19073: 16,
        19183: 9,
        19503: 35,
        19515: 1,
        19527: 6,
        19546: 12,
        19555: 33,
        19794: 125,
    }
    assert sum(not r["bytes"] for r in rows) == 74
    main = {}
    replies = {}
    for x in rows:
        assert re.fullmatch("[a-f0-9]{64}", x["sha256"])
        n = x["number"]
        base = f"https://github.com/django/django/pull/{n}"
        when = instant(x["created"])
        assert when <= instant(x["updated"] or x["created"])
        if base == x["url"]:
            main[n] = x
            assert re.fullmatch("[a-f0-9]{40}", x["proposed"])
        else:
            assert x["url"].startswith(base + "#") and when >= instant(main[n]["created"])
            replies[x["url"].split("#")[1]] = x
    changes = records("django-nulls")
    releases = records("django-release")
    (project,) = [r for r in histories() if r["project"] == "django/django"]
    t = {k[0]: k[1] for k in project["events"]}
    ids = list(t)
    october = ids[ids.index(releases[16]["head"]) + 3]
    landed = {
        19073: changes[1]["head"],
        19183: changes[3]["head"],
        19503: changes[5]["head"],
        19555: changes[7]["head"],
        19794: october,
    }
    for n, pr in main.items():
        assert pr["landed"] == landed.get(n)
        if n in landed:
            assert instant(pr["merged_at"]) == t[landed[n]]
        else:
            assert pr["merged_at"] is None
    assert t[october] == t[releases[16]["head"]]

    def claim(number, key, terms):
        r = replies[key]
        assert r["number"] == number and set(terms.split()) <= set(r["words"])
        return instant(r["updated"] or r["created"])

    # The old patch entered the repository separately. Its PR is closed without a merge.
    assert (
        claim(3825, "discussion_r22777475", "When condition result for_save=False")
        < 1421104534
        < t[landed[19073]]
        < t[landed[19183]]
        < claim(19503, "discussion_r2116274178", "3825 24031 for_save Case bulk_update")
        < claim(19503, "issuecomment-2946669036", "None Value JSONField SQL NULL 00c690e")
        < claim(19503, "issuecomment-2949147586", "36445 36419")
        < t[landed[19503]]
        < instant(main[19546]["created"])
        < instant(main[19555]["created"])
        < claim(19555, "discussion_r2145333784", "condition for_save=False twice drift")
        < claim(19555, "discussion_r2145585063", "condition composite")
        < t[landed[19555]]
        < claim(19794, "discussion_r2455306538", "JSONNull Value bulk_update 36445")
        < t[october]
    )
    assert set("36453 c1fa3fd condition".split()) <= set(main[19555]["words"])
    return len(rows)


if __name__ == "__main__":
    print("Django PR sources", verify())
