"""Sharp descriptive bounds when a paired judgment may take any recorded value."""

import argparse
import json
from collections import defaultdict
from itertools import product

if __package__:
    from .file_control import LABELS, P, assemble, csv_text, emit, key, read, top
else:
    from file_control import LABELS, P, assemble, csv_text, emit, key, read, top


def reachable(left, right, allowed):
    """For each pair set the bit for every method that would benefit from a hit."""
    result = {0}
    for k in sorted(left | right):
        mask = int(k in left) | (int(k in right) << 1)
        result = {state | (mask if value else 0) for state in result for value in allowed[k]}
    return {(int(bool(x & 1)), int(bool(x & 2))) for x in result}


def test():
    # Both methods see c. Its relevance must have a consistent effect on both sides.
    a, b = {"a", "c"}, {"b", "c"}
    for v in product(({False}, {True}, {True, False}), repeat=3):
        permitted = dict(zip("abc", v))
        assert reachable(a, b, permitted) == {(int(x or z), int(y or z)) for x, y, z in product(*v)}
    assert reachable(set(), set(), {}) == {(0, 0)}


def bounds(selections, allowed):
    lo, hi, left, right = 0, 0, 0, 0
    for a, b in selections:
        states = reachable(a, b, allowed)
        values = [x - y for x, y in states]
        lo += min(values)
        hi += max(values)
        left += int(any(allowed[k][0] for k in a))
        right += int(any(allowed[k][0] for k in b))
    assert lo <= left - right <= hi
    return dict(memory=left, history=right, difference=left - right, low=lo, high=hi)


def selections(groups, mode):
    for items in groups.values():
        cap = sum(x["regional"] for x in items) if mode == "regional_budget" else int(mode[-1])
        a = top(items, "regional", "combined", cap)
        b = top(items, "log", "combined", cap)
        yield {key(r) for r in a}, {key(r) for r in b}


def make():
    test()
    rows, _ = assemble()
    base = json.loads((P / "control-results.json").read_text())
    inv = {key(x): x["labels"].split("|") for x in read(P / "inventory.csv")}
    direct = {key(x): x["assessment"] for x in read(P / "revisit-checks.csv")}
    results = []
    for scope in ("all", "additional"):
        groups = defaultdict(list)
        for r in rows:
            if scope == "all" or not r["history"]:
                groups[r["id"]].append(r)
        for mode in ("regional_budget", "cap1", "cap3"):
            chosen = list(selections(groups, mode))
            affected = {k for a, b in chosen for k in a | b}
            old = base[scope][mode]["methods"]
            log = old["log_combined" if mode == "regional_budget" else "log"]
            for objective, hits in [("decision", LABELS[:2]), ("revision", ["revise"])]:
                options = {}
                for row in rows:
                    k = key(row)
                    assert row["assessment"] in inv[k]
                    readings = [row["assessment"], *inv[k]]
                    if k in direct:
                        readings.append(direct[k])
                    options[k] = [s in hits for s in readings]
                values = bounds(chosen, options)
                if objective == "decision":
                    assert values["memory"] == old["observed"]["jobs"]
                    assert values["history"] == log["jobs"]
                results.append(
                    dict(
                        scope=scope,
                        mode=mode,
                        objective=objective,
                        union=len(affected),
                        disputed=sum(len(set(options[k])) > 1 for k in affected),
                        **values,
                    )
                )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    text = csv_text(make())
    emit(P / "decision-stability.csv", text, a.write)
    print(text, end="")
