"""Trace localized repair outcomes to the stage where each pair separated."""

import argparse
import json
from collections import Counter

if __package__:
    from .verify import PAPER, load, rows
else:
    from verify import PAPER, load, rows

STATES = ("empty_at_cap", "other_empty", "no_edit", "failed_edit", "passed")
ARMS = ("archive", "source", "summary")
PAIRS = (("summary", "archive"), ("summary", "source"), ("source", "archive"))


def stage(r):
    if not r["patch"]:
        assert r["status"] == "parse" and not int(r["resolved"])
        if not int(r["visible"]):
            return int(r["finish"] != "token_cap")
        return 2
    assert int(r["visible"]) and r["status"] != "parse" and r["repeat_hash"]
    return 3 + int(r["resolved"])


def compare(pairs):
    grid = [[0] * len(STATES) for _ in STATES]
    agree_patch = 0
    for a, b in pairs:
        p, q = stage(a), stage(b)
        grid[p][q] += 1
        if a["patch"] and a["patch"] == b["patch"]:
            assert p == q
            agree_patch += 1
    gains = grid[-1][:-1]
    losses = [r[-1] for r in grid[:-1]]
    change = [x - y for x, y in zip(gains, losses)]
    n = len(pairs)
    assert n in (167, 334)
    shared = sum(sum(r[3:]) for r in grid[3:])
    assert 0 <= agree_patch <= shared
    return dict(
        n=n,
        left=[sum(r) for r in grid],
        right=[sum(r) for r in zip(*grid)],
        rows_left=grid,
        both_edits=shared,
        identical_edit=agree_patch,
        gains=gains,
        losses=losses,
        net=sum(change),
        fraction_from_two_edits=change[-1] / n,
        fraction_from_one_edit=sum(change[:3]) / n,
    )


def totals(records):
    calls = [r for r in records if not r["reuse"]]
    return dict(
        cells=len(records),
        attended=len(calls),
        caps=sum(r["finish"] == "token_cap" for r in calls),
        at_limit_without_text=sum(stage(r) == 0 for r in calls),
        stages=[sum(stage(r) == j for r in calls) for j in range(5)],
        tokens={k: sum(int(r[k]) for r in calls) for k in ("input", "read", "write", "output")},
    )


def panel(name):
    trial = rows(name + "-repairs")
    stored = load(name + "-results")
    n = 2 if name == "local" else 1
    jobs = sorted({r["id"] for r in trial})
    order = [(k, i) for k in jobs for i in range(n)]
    lookup = {(r["id"], r["arm"], int(r["copy"])): r for r in trial}
    assert len(jobs) == 167 and len(lookup) == len(trial) == 501 * n
    pairs = {}
    for a, b in PAIRS:
        label = a + "_vs_" + b
        v = compare([(lookup[k, a, i], lookup[k, b, i]) for k, i in order])
        question = stored["questions"][label]["resolved"]
        assert abs(v["net"] / len(order) - question["mean"]) < 1e-10
        for arm, pos in [(a, "left"), (b, "right")]:
            grades = stored["arms"][arm]
            assert sum(v[pos][3:]) == grades["patched"] and v[pos][4] == grades["resolved"]
        pairs[label] = v
    kinds = Counter(r["model"] for r in trial)
    assert len(kinds) == 1
    return dict(by_compare=pairs, actual=totals(trial)), lookup


def run(which):
    out = dict(stage_order=STATES)
    seen = {}
    for which_panel in which:
        out[which_panel], seen[which_panel] = panel(which_panel)
    if "local" in seen:
        q = seen["local"]
        tasks = sorted({k for k, a, i in q})
        out["second_vs_first"] = {}
        for a in ARMS:
            both = [(q[k, a, 1], q[k, a, 0]) for k in tasks]
            assert all(x["seed"] != y["seed"] and x["request"] == y["request"] for x, y in both)
            out["second_vs_first"][a] = compare(both)
        if "direct" in seen:
            out["direct_vs_first"] = {}
            for a in ARMS:
                both = [(seen["direct"][k, a, 0], q[k, a, 0]) for k in tasks]
                assert all(
                    x["model"] == y["model"] and (x["client"], y["client"]) == ("off", "low")
                    for x, y in both
                )
                assert all(
                    x[t] == y[t]
                    for x, y in both
                    for t in ("seed", "sequence", "origin", "note_input", "reuse")
                )
                out["direct_vs_first"][a] = compare(both)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--only", nargs="+", choices=["local", "strong", "direct"])
    a = parser.parse_args()
    report = run(a.only or ("local", "strong", "direct"))
    for n in ("local", "strong", "direct"):
        if n in report:
            for k, v in report[n]["by_compare"].items():
                print(
                    n,
                    k,
                    v["n"],
                    "gains",
                    v["gains"],
                    "losses",
                    v["losses"],
                    "both applicable",
                    v["both_edits"],
                )
    if a.only:
        assert not a.write
        return
    path = PAPER / "reader-flow.json"
    body = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if a.write and not path.exists():
        path.write_text(body, encoding="utf-8")
    assert path.read_text(encoding="utf-8") == body


if __name__ == "__main__":
    main()
