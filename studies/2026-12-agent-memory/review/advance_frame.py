"""Reconstruct all calendar links, the blind reading order and replay schedule."""

import argparse
import json
import re
from collections import defaultdict

if __package__:
    from .advance import YEAR_STOP, read, verified
    from .citation_frame import WEEK, build, histories, identify, info, take
    from .citation_history import verify_projects
else:
    from advance import YEAR_STOP, read, verified
    from citation_frame import WEEK, build, histories, identify, info, take
    from citation_history import verify_projects

STOP = 1798761600


def frame():
    index = iter(read("references"))
    pairs = []
    for row in histories():
        v = next(index)
        assert (v["project"], v["tip"]) == (row["project"], row["tip"])
        matches = {i: [ids, nums] for i, ids, nums in v["matches"]}
        assert list(matches) == sorted(matches) and len(matches) == len(v["matches"])
        chain = []
        for i, e in enumerate(row["events"]):
            assert e[1] < STOP
            chain.append(e[:3] + matches.pop(i, [[], []]))
        assert not matches
        pairs.extend(identify(row["project"], chain, YEAR_STOP, STOP))
    assert not list(index)
    inputs = list(read("inputs"))
    sample = take(pairs)
    assert len(inputs) == len(sample)
    for r, d in zip(inputs, sample):
        for k in ("new_body", "old_body"):
            assert re.fullmatch("[0-9a-f]{64}", r.pop(k))
        assert r == d
    lagged = [r for r in pairs if r["lag"] >= WEEK]
    recent = take(lagged, None)
    assert len({(r["project"], r["pos"]) for r in lagged}) == len(recent)
    assert recent[:768] == sample
    return build()[2], lagged, recent, sample, pairs


def plan(cases):
    positions = defaultdict(set)
    for r in cases[0] + cases[2]:
        positions[r["project"]].add(r["pos"])
    for row, d, _ in verified():
        name = row["project"]
        reviews = (positions.pop(name, set()) | set(d["traffic"])) - {0}
        if not reviews:
            continue
        revs = [e[0] for e in row["events"]]
        sources = {i for i in d["selected"] if i < max(reviews)}
        yield name, revs, sources, set(), reviews
    assert not positions


def projects(cases):
    yield from verify_projects(plan(cases), read("history"))


def report(cases):
    early, lagged, recent, sample, pairs = cases
    tasks = list(plan(cases))
    return dict(
        earlier=info(early),
        all=info(pairs),
        lagged=info(lagged),
        selected=info(recent),
        sample=info(sample),
        replay=dict(
            projects=len(tasks),
            offers=sum(len(r[2]) for r in tasks),
            reviews=sum(len(r[4]) for r in tasks),
        ),
    )


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    write = p.parse_args().write
    data = frame()
    summary = report(data)
    check("advance-counts.json", json.dumps(summary, indent=2, sort_keys=True) + "\n", write)
    emit_table("advance-links", data[-1], write)
    emit_table("advance-sample", data[3], write)
    print(summary)
