"""Is the particular point absent even when the cited revision misses the first five?"""

import argparse
import json
from collections import Counter

if __package__:
    from .advance import read as recent
    from .citation_frame import sha
    from .citation_history import read as past
    from .claim_evidence import judgments, validate
    from .lasting import complete
    from .slate_design import choice_set
    from .verify import records, rows
else:
    from advance import read as recent
    from citation_frame import sha
    from citation_history import read as past
    from claim_evidence import judgments, validate
    from lasting import complete
    from slate_design import choice_set
    from verify import records, rows

READINGS = ("code", "git")


def jobs():
    index = {r["later"]: r for r in complete() if r["grade"][0] in "FCK"}
    for s, g in choice_set(records("slates")):
        item = index.pop(s["id"])
        assert (s["project"], s["older"], g) == (item["project"], item["earlier"], item["grade"])
        yield s, item
    assert not index


def wanted():
    result = {
        p["later"]: (r, p)
        for r, p in jobs()
        if p["fate_code"] in "SQ" and not 1 <= r["original"] <= 5
    }
    assert len(result) == 69
    return result


def order(selected, phase):
    assert phase in READINGS
    return sorted(selected, key=lambda t: sha("gap|" + phase + "|" + t))


def inputs(selected):
    known = {}
    for part in ("citation", "reserve", "advance"):
        for r in records(part + "-inputs"):
            for key, slot in [("earlier", "old_body"), ("later", "new_body")]:
                assert known.setdefault(r[key], r[slot]) == r[slot]
    pool = set(selected)
    for period, read in [("past", past), ("recent", recent)]:
        for project in read("search"):
            for query in project["queries"]:
                name = query["head"]
                if name not in pool:
                    continue
                s, p = selected[name]
                if period != s["period"]:
                    continue
                pool.remove(name)
                assert (
                    query["parent"] == s["query"]["parent"] and project["project"] == s["project"]
                )
                assert query["pos"] == s["query"]["pos"]
                older = sorted(
                    s["candidates"],
                    key=lambda v: sha("|".join(("substitute", s["project"], name, v["head"]))),
                )
                assert len(older) == 5 and all(v["pos"] < query["pos"] for v in older)
                yield name, query, older, known
    assert not pool


def inspect_views(preflight):
    selected = wanted()
    cards = {c["later"]: c for c in records("gap-views")}
    assert len(cards) == len(selected) == len(records("gap-views"))
    marks = {}
    if not preflight:
        for k in READINGS:
            entries = judgments("gap" + k, len(selected))
            for n, (t, entry) in enumerate(zip(order(selected, k), entries), 1):
                info = marks.setdefault(t, {})
                info.update(validate(cards[t][k], entry, k))
                info[k + "_reading"] = n
    similar = {c["review"]: c for c in records("cited-views")}
    overlap = 0
    for name, q, old, known in inputs(selected):
        card = cards.pop(name)
        if name in similar:
            assert card["code"] == similar[name]["code"]
            overlap += 1
        present = [f for f in q["files"] if f["runs"]]
        assert len(card["code"]) == len(present)
        for item, window in zip(card["code"], present):
            assert item["path"] == window["path"] and item["sha"] == window["blob"]
            assert [i for i, _ in item["sizes"]] == [
                v for x, y, _ in window["runs"] for v in range(x, y + 1)
            ]
        assert len(card["git"]) == len(old)
        for v, message in zip(old, card["git"]):
            rev = v["head"]
            assert (message["rev"], message["pos"]) == (rev, v["pos"])
            if rev in known:
                assert message["sha"] == known[rev]
            assert [i for i, _ in message["sizes"]] == list(range(1, len(message["sizes"]) + 1))
    assert not cards and overlap == 20
    return marks


def classified():
    marks = inspect_views(False)
    depth = {r["id"]: r for r in records("slate-depth")}
    previous = {r["later"]: r for r in rows("cited-access")}
    for s, t in jobs():
        d = depth[s["id"]]
        old = t["earlier"]
        pool = {rev for group in d["components"].values() for rev in group}
        assert s["original"] == 0 or (s["original"] <= 20) == (old in d["twenty"])
        assert (old in d["twenty"]) == (1 <= s["original"] <= 20)
        assert d["twenty"][:5] == [c["head"] for c in s["candidates"]]
        seen = old in d["twenty"][:5]
        tested = t["fate_code"] in "SQ"
        row = {
            k: t[k]
            for k in (
                "project",
                "batch",
                "index",
                "earlier",
                "later",
                "grade",
                "origin",
                "origin_code",
                "origin_note",
                "fate_code",
                "fate_note",
            )
        }
        row.update(
            days=s["days"],
            shared=s["shared"],
            rank=s["original"],
            first=int(seen),
            twenty=int(old in d["twenty"]),
            across=int(old in pool),
            count20=len(d["twenty"]),
            cost=len(pool),
            truncated=s["shortened"],
            old_short=s["source_short"],
            partial=s["limited"],
            tested=int(tested),
        )
        if tested and not seen:
            row.update(marks.pop(s["id"]))
            a, b = row["code_mark"], row["git_mark"]
            row.update(support=int("D" in (a, b)), clue=int("P" in (a, b)))
            if s["id"] in previous:
                r = previous[s["id"]]
                assert r["earlier"] == old
                row["previous"] = r["code_mark"]
        if tested:
            row["direct"] = int(seen or row["support"])
            row["generous"] = int(seen or row["support"] or row["clue"])
            row["limited"] = int(
                any(row.get(k) for k in ("partial", "truncated", "code_cut", "git_cut"))
            )
        yield row
    assert not marks


def describe(data):
    n = len(data)

    def total(key):
        return sum(t.get(key, 0) for t in data)

    def counts(k):
        return dict(Counter(t[k] for t in data if k in t))

    asked = [t for t in data if t["tested"]]
    gaps = [t for t in asked if not t["direct"]]
    duplicate = Counter(t["previous"] + t["code_mark"] for t in data if "previous" in t)
    return dict(
        n=n,
        projects=len(counts("project")),
        sources=len(counts("earlier")),
        first=total("first"),
        twenty=total("twenty"),
        union=total("across"),
        work=total("cost"),
        work20=total("count20"),
        zero=counts("rank").get(0, 0),
        partial=total("partial"),
        truncated=total("truncated"),
        old_short=total("old_short"),
        tested=len(asked),
        support=total("support"),
        direct=total("direct"),
        generous=total("generous"),
        code=counts("code_mark"),
        git=counts("git_mark"),
        duplicate=duplicate,
        cuts=[total(k + "_cut") for k in READINGS],
        empty=sum(t.get("code_sources") == 0 for t in asked),
        unresolved=len(gaps),
        limited=sum(t["limited"] for t in gaps),
        within20=sum(t["twenty"] for t in gaps),
        component=sum(t["across"] for t in gaps),
        wider=sum(t["across"] or t["twenty"] for t in gaps),
        unshared=sum(not t["shared"] for t in gaps),
        beyond=[t["later"] for t in gaps if not (t["across"] or t["twenty"])],
    )


def report(data):
    out = {}
    for label in ("all", "early", "citation", "reserve", "advance"):
        batch = [
            r
            for r in data
            if label in ("all", r["batch"]) or label == "early" and r["batch"] != "advance"
        ]
        test = [r for r in batch if r["tested"]]
        out[label] = {"frame": describe(batch), "all": describe(test)}
        for col, letters in (("origin_code", "RG"), ("fate_code", "SQ")):
            for x in letters:
                out[label][x] = describe([r for r in test if r[col] == x])
        out[label]["other"] = describe([r for r in test if r["project"] != "django/django"])
    return out


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--preflight", action="store_true")
    a = p.parse_args()
    if a.preflight:
        inspect_views(True)
        print("Confirmed", len(wanted()), "pairs of evidence views")
    else:
        data = list(classified())
        result = report(data)
        emit_table("statement-gaps", data, a.write)
        check("statement-gaps.json", json.dumps(result, sort_keys=True, indent=2) + "\n", a.write)
        print("Among references with reuse or qualification", result["all"]["all"])
