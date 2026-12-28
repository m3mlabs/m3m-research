"""Check every subsequent visit to the original file against the path calendar."""

import argparse
from collections import defaultdict

if __package__:
    from .citation_frame import histories
    from .file_calendar import decode
    from .upkeep_frame import P, anchors, read, sha
else:
    from citation_frame import histories
    from file_calendar import decode
    from upkeep_frame import P, anchors, read, sha


def calendar():
    rows = list(anchors())
    projects = {t["project"] for t, _, _ in rows}
    history = {h["project"]: h for h in histories() if h["project"] in projects}
    calendars = {
        d["project"]: d
        for k in range(1, 7)
        for d in read(P / ("other-files-" + str(k) + ".jsonl"))
        if d["project"] in projects
    }
    previous = defaultdict(dict)
    for r in read(P / "channel-follow.csv"):
        previous[int(r["n"])][r["revision"]] = r["kind"]
    for t, text, terms in rows:
        q = t["project"]
        index = calendars[q]
        events = history[q]["events"]
        assert index["tip"] == t["tip"] == events[-1][0]
        assert len(events) == len(index["changes"])
        assert events[t["pos"]][:2] == [t["landing"], t["at"]]
        path = index["paths"].index(sha(t["path"]))
        earlier = previous[t["n"]].copy()
        visits = []
        meta = None
        for i in range(t["pos"], len(events)):
            op = next((v for v in index["changes"][i] if v // 25 == path), None)
            if op is None:
                assert i != t["pos"]
                continue
            p, old, new = decode(op)
            assert p == path
            if i == t["pos"]:
                assert bool(t["line"]) == (new in (1, 2))
            else:
                assert old == meta
                rev, at = events[i][:2]
                visits.append(
                    dict(
                        pos=i,
                        prev=events[i - 1][0],
                        rev=rev,
                        at=at,
                        old=old,
                        new=new,
                        returning=earlier.pop(rev, ""),
                    )
                )
            meta = new
        assert (5 * path + meta in index["final"]) == bool(meta)
        out = [
            dict(pos=i, prev=events[i - 1][0], rev=r[0], at=r[1], returning=earlier[r[0]])
            for i, r in enumerate(events)
            if r[0] in earlier
        ]
        assert len(out) == len(earlier) and all(v["pos"] > t["pos"] for v in out)
        yield t, text, terms, visits, out


def near(before, after, edits):
    if len(before) != len(after):
        return True
    if len(before) != 1:
        return False
    i = before[0]
    return any(
        (i - 3 <= start + length - 1 and start <= i + 3) if length else (i - 4 <= start <= i + 3)
        for start, length, *_ in edits
    )


def sample(t, seq, all_count):
    keys = {r["rev"] for r in seq if r["returning"] or len(r["before"]) != len(r["after"])}
    n = max(0, 128 - len(keys)) if all_count > 4000 else len(seq)
    offer = sorted(
        [v["rev"] for v in seq if v["rev"] not in keys],
        key=lambda rev: sha("upkeep|" + str(t["n"]) + "|" + rev),
    )
    return keys | set(offer[:n])


def validate():
    data = read(P / "upkeep-paths.jsonl")
    plans = list(calendar())
    size = sum(len(s) for _, _, _, s, _ in plans)
    assert len(data) == len(plans)
    for d, (t, text, terms, seq, out) in zip(data, plans):
        assert t["n"] == d["n"] and d["outside"] == out and len(d["events"]) == len(seq)
        chosen = sample(t, d["events"], size)
        loc = d["origin"]
        assert len(loc) == t["copies"] and (not loc or t["line"] in loc)
        for v, r in zip(seq, d["events"]):
            assert all(r[k] == z for k, z in v.items())
            assert loc == r["before"]
            loc = r["after"]
            assert sorted(set(loc)) == loc and all(x >= 1 for x in loc)
            if not r["new"]:
                assert not loc
            assert all(len(edit) == 4 and all(x >= 0 for x in edit) for edit in r["edits"])
            assert r["close"] == near(r["before"], loc, r["edits"])
            assert r["inspect"] == (r["rev"] in chosen)
        assert d["tip"] == loc
        yield t, text, terms, d


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--schedule", action="store_true")
    if p.parse_args().schedule:
        jobs = list(calendar())
        for t, _, _, v, b in jobs:
            print(t["n"], len(v), sum(bool(r["returning"]) for r in v), len(b))
        print("All", sum(len(v) for _, _, _, v, _ in jobs))
    else:
        cases = list(validate())
        print("Verified", len(cases), sum(len(d["events"]) for *_, d in cases))
