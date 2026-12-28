"""Freeze trial order independently of the local model and of the later answers."""

import argparse
import json
import re
from collections import Counter

if __package__:
    from .slate_design import DIGITS, VISIBLE, assignments, choice_set, seed, signature
    from .threads import check
    from .verify import records
else:
    from slate_design import DIGITS, VISIBLE, assignments, choice_set, seed, signature
    from threads import check
    from verify import records

BOUNDS = dict(title=48, paths=48, message=192, patch=384, query=1024, excerpt=VISIBLE)
WEIGHTS = "8f55c0174eea7d6ee46ccaefdc1b59b219800209"


def digest(s):
    assert re.fullmatch("[0-9a-f]{64}", s)


def inventory():
    slates = records("slates")
    material = records("slate-material")
    index = {r["head"]: r for r in material}
    assert len(index) == len(material) == 4001
    required = set()
    for row in slates:
        if not 0 < row["original"] <= 5:
            continue
        for item in [row["query"]] + row["candidates"]:
            rev = item["head"]
            required.add(rev)
            d = index[rev]
            assert (item["patch"], row["project"]) == (d["patch"], d["project"])
            assert d["reduced"] == (item["size"] > 262144)
            if rev == row["id"]:
                assert "query" in d["pieces"]
            else:
                assert item["pos"] < row["query"]["pos"]
                assert set(BOUNDS).difference(d["pieces"]) <= {"query"}
                for name in ("log", "author", "input"):
                    digest(d[name])
                assert 1 <= d["tokens"] <= 1024
    assert required == set(index)
    for event in material:
        for name, t in event["pieces"].items():
            digest(t["digest"])
            assert 0 <= t["tokens"] <= BOUNDS[name]
            assert type(t["truncated"]) is bool
    eligible = list(choice_set(slates))
    assert Counter(d["period"] for d, _ in eligible) == {"past": 739, "recent": 247}
    return index


def schedules(write=False):
    index = inventory()
    queue = assignments()
    writers = {}
    assert len(queue) == 606 and sum(bool(v["repeat"]) for v in queue) == 24
    assert len(set(s["id"] for s in queue)) == len(queue)
    for v in queue:
        assert len(set(v["order"])) == len(DIGITS)
        for rev in v["order"]:
            source = index[rev]
            writers.setdefault(rev, dict(head=rev, seed=seed(rev), source=signature(source)))
    assert len(writers) == 2409
    for label, data in [("orders", queue), ("authors", list(writers.values()))]:
        body = "".join(
            json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in data
        )
        check("slate-" + label + ".jsonl", body, write)
    return queue, index, writers


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    q, _, w = schedules(a.write)
    print(len(w), "authors and", 8 * len(q), "reader prompts plus 24 repeat computations")
