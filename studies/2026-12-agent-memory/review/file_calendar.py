"""Replay anonymous file timelines from mode transitions on each first-parent chain."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import chain

if __package__:
    from .advance import verified
    from .citation_frame import sha
    from .slate_orders import digest
    from .threads import check
    from .verify import records
else:
    from advance import verified
    from citation_frame import sha
    from slate_orders import digest
    from threads import check
    from verify import records

MODES = ("000000", "100644", "100755", "120000", "160000")
ORDINARY = (1, 2)


def decode(code):
    path, change = divmod(code, 25)
    return path, change // 5, change % 5


def matches(data, known, index):
    """Compare literal path sets, their complete prefixes and both ends of the file change."""
    assert known["project"] == data["project"] and known["tip"] == data["tip"]
    lookup = {key: i for i, key in enumerate(data["paths"])}
    keys = [lookup[sha(p)] for p in known["paths"]]
    end = max(known["reviews"])
    for expected, path in zip(known["histories"], keys):
        assert expected == [i for i in index[path] if i <= end]
    for t in known["sites"]:
        pairs = {p: (MODES[lo], MODES[hi]) for p, lo, hi in map(decode, data["changes"][t["pos"]])}
        assert set(pairs) == {keys[j] for j in t["paths"]}
        assert [j for j in t["paths"] if data["tags"][keys[j]] & 1] == t["production"]
        for j, before, after, _ in t["files"]:
            assert pairs[keys[j]] == (before[0], after[0])


def validate(d, history, offers, sources):
    digest(d["check"])
    assert d["tip"] == history["events"][-1][0] and d["project"] == history["project"]
    assert d["paths"] == sorted(set(d["paths"]))
    assert len(history["events"]) == len(d["changes"])
    assert len(d["paths"]) == len(d["tags"])
    assert all(0 <= j <= 7 for j in d["tags"])
    for key in d["paths"]:
        digest(key)
    features = {i: (n, prod, test) for i, *_, n, prod, test in offers["data"]}
    totals = Counter(
        projects=1,
        history=len(d["changes"]),
        paths=len(d["paths"]),
        original=len(sources),
        checked_sites=sum(len(r["sites"]) for r in sources),
    )
    tree = {}
    index = defaultdict(list)
    for i, operations in enumerate(d["changes"]):
        probed = invalid = 0
        tests = False
        last = -1
        for p, old, new in map(decode, operations):
            assert last < p < len(d["paths"]) and (old or new)
            last = p
            index[p].append(i)
            assert tree.get(p, 0) == old
            if new:
                tree[p] = new
            else:
                del tree[p]
            probed += d["tags"][p] & 1
            invalid |= d["tags"][p] & 4
            tests |= bool(d["tags"][p] & 2)
            totals["operations"] += 1
            totals["removed"] += int(not new)
            totals["ordinary"] += int(new in ORDINARY)
        if i in features:
            assert features.pop(i) == (len(operations), -1 if invalid else probed, int(tests))
            totals["checked_offers"] += 1
    assert len(index) == len(d["paths"]) and not features
    assert sorted(5 * p + m for p, m in tree.items()) == d["final"]
    for original in sources:
        matches(d, original, index)
    totals["tip_paths"] = len(tree)
    return totals


def timelines():
    old = defaultdict(list)
    for k in ("citation-history", "advance-history"):
        for p in records(k):
            old[p["project"]].append(p)
    source = iter(chain.from_iterable(records("other-files-" + str(i)) for i in range(1, 7)))
    for h, r, choices in verified():
        d = next(source)
        stats = validate(d, h, r, old.pop(h["project"], []))
        yield h, d, set(r["selected"]), stats
    assert not list(source) and not old


def emit(write):
    logs = {h["project"]: stats for h, d, w, stats in timelines()}
    total = sum(logs.values(), Counter())
    assert total["projects"] == 78 and total["history"] == 240651
    summary = dict(total=total, projects=logs)
    check("file-calendar.json", json.dumps(summary, sort_keys=True, indent=2) + "\n", write)
    print(dict(total))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    emit(p.parse_args().write)
