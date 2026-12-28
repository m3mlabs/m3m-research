"""A single bounded-mean sensitivity for the forty contrasts listed in paper/forty.md."""

import argparse
from collections import defaultdict

from family import initial, paired, unknown
from ticket_paths import emit_table
from verify import load, rows

SIZE = 40


def first():
    saved = rows("joint")
    fresh = initial(SIZE)
    assert len(fresh) == len(saved) == 21
    for before, now in zip(saved, fresh):
        assert before["contrast"] == now["contrast"]
        assert int(before["n"]) == now["n"] and int(before["complete"]) == now["complete"]
        if now["complete"]:
            assert float(before["mean"]) == now["mean"]
            assert now["lower"] <= float(before["lower"]) <= float(before["upper"]) <= now["upper"]
    yield from fresh


def table(name, slot="arm", **constraints):
    cells = defaultdict(dict)
    for r in rows(name):
        if all(r[k] == v for k, v in constraints.items()):
            group = cells[r["id"]]
            assert r[slot] not in group
            group[r[slot]] = r
    return cells


def binary(code, groups, earlier, later, n, published, key="resolved"):
    v = []
    for t in groups.values():
        if earlier not in t or later not in t:
            continue
        x, y = t[earlier].get(key), t[later].get(key)
        if x in ("", None) or y in ("", None):
            continue
        a, b = float(x), float(y)
        assert 0 <= a <= 1 and 0 <= b <= 1
        assert all(
            j in (0, 1) or (key == "ok" and abs(3 * j - round(3 * j)) < 1e-8) for j in (a, b)
        )
        v.append(b - a)
    return paired(code, v, n, published.get("mean"), SIZE)


def merge():
    yield binary(
        "files", table("merge-sessions"), "files", "both", 64, load("merge-results")["all"]
    )


def confirmation():
    for model in ("opus", "qwen"):
        stem = "ratify-" + model
        q = load(stem + "-results")["contrasts"]["confirmed"]["resolved"]
        yield binary(
            "confirm-" + model,
            table(stem + "-sessions"),
            "proposed",
            "confirmed",
            192,
            q.get("estimate", {}),
        )


def dates():
    summary = load("supersession-results")["summaries"]["all"]["changes"]
    observed = table("supersession-sessions")
    for name, x, y, score in [
        ("current", "sep_proposed", "sep_confirmed", "resolved"),
        ("obsolete", "nov_proposed", "nov_confirmed", "stale"),
        ("fix", "nov_confirmed", "repair", "resolved"),
    ]:
        yield binary("dates-" + name, observed, x, y, 512, summary[name].get("estimate", {}), score)


def issues():
    d = load("unmarked-results")["contrasts"]
    g = table("unmarked-sessions")
    for code, x, y in [("lost", "absent", "preserved"), ("kept", "available", "linked")]:
        yield binary("discussion-" + code, g, x, y, 114, d[code].get("main", {}))


def displays():
    d = load("receipts-results")["summaries"]["all"]["comparisons"]
    g = table("receipts-sessions")
    for code, x, y in [
        ("preservation", "gap", "preserve"),
        ("authorship", "copy", "preserve"),
        ("redundancy", "archive", "current"),
        ("narrow", "focus", "current"),
    ]:
        yield binary("display-" + code, g, x, y, 640, d[code]["estimate"])


def unit_scores(g):
    for t in g.values():
        if {"count", "amount", "zero"} <= t.keys():
            count, quantity = (int(t[w][w]) for w in ("count", "amount"))
            ambiguous = int(t["zero"]["count"]) + int(t["zero"]["amount"])
            assert ambiguous <= 1
            yield (count + quantity - ambiguous) / 2


def units():
    d = load("units-results")["summaries"]["all"]["pairs"]["zero_mem"]["mean"]["estimate"]
    yield paired("example", list(unit_scores(table("units-sessions"))), 192, d.get("mean"), SIZE)


def allocation():
    d = load("queue-results")["values"]
    for stage, code, x, y in [
        ("capture", "capture", "uniform", "standard"),
        ("capture", "wording", "standard", "clarified"),
        ("upkeep", "upkeep", "renew", "standard"),
    ]:
        g = table("queue-portfolios", "policy", regime="partial", stage=stage)
        t = d[stage + "_partial"]["comparisons"][code]
        assert (t["left"], t["right"]) == (x, y)
        yield binary("allocation-" + code, g, x, y, 640, t.get("estimate", {}), "ok")


def ranks(rows, x, y):
    ids = {r["id"] for r in rows}
    assert len(rows) == len(ids)
    for r in rows:
        if r["period"] == "past" and r[x] and r[y]:
            a, b = int(r[x]), int(r[y])
            assert 0 <= a <= 5 and 0 <= b <= 5
            assert (a == 0) == (b == 0) == (int(r["git"]) == 0)
            yield int(b == 1) - int(a == 1)


def slate():
    d = load("slate-results")["past"]["frame"]
    r = rows("slate-choices")
    for x, y in [("excerpt", "note"), ("source", "both")]:
        yield paired("rank-" + y, list(ranks(r, x, y)), 739, d[y]["mean"], SIZE)


def late():
    d = load("late-results")["past"]["all"].get("comparison", {})
    yield paired(
        "rank-late", list(ranks(rows("late-choices"), "note", "late")), 739, d.get("mean"), SIZE
    )


SOURCES = (first, merge, confirmation, dates, issues, displays, units, allocation, slate, late)


def checks():
    a = list(
        ranks(
            [
                dict(id="1", period="past", git="2", x="1", y="2"),
                dict(id="2", period="past", git="0", x="0", y="0"),
                dict(id="3", period="past", git="2", x="3", y="1"),
                dict(id="4", period="recent", git="5", x="4", y="1"),
                dict(id="5", period="past", git="2", x="", y="1"),
            ],
            "x",
            "y",
        )
    )
    assert a == [-1, 0, 1]
    g = {
        0: {
            "zero": {"count": "1", "amount": "0"},
            "count": {"count": "1"},
            "amount": {"amount": "1"},
        }
    }
    assert list(unit_scores(g)) == [0.5]
    q = {0: {"x": {"ok": "0.66666666667"}, "y": {"ok": "1"}}}
    assert not binary("check", q, "x", "y", 2, {}, "ok")["complete"]
    assert abs(binary("check", q, "x", "y", 1, dict(mean=1 / 3), "ok")["mean"] - 1 / 3) < 1e-8


def main(write, subset):
    checks()
    result = []
    for func in SOURCES:
        if not subset or func.__name__ in subset:
            group = list(func())
            result.extend(group)
            print(
                func.__name__,
                len(group),
                "complete",
                sum(r["complete"] for r in group),
                "exclude zero",
                [r["contrast"] for r in group if r.get("excludes_zero")],
            )
    assert len({r["contrast"] for r in result}) == len(result)
    if not subset:
        assert len(result) == SIZE
        prefix = {r["contrast"]: r for r in rows("window-comparisons")}
        assert len(prefix) == 9
        original = []
        extended = False
        for v in result:
            key = v["contrast"]
            if key in prefix:
                t = prefix[key]
                assert int(t["scheduled"]) == v["n"]
                early, later = int(t["first_n"]), int(t["combined_n"])
                assert bool(v["complete"]) == (later == v["n"])
                if v["complete"]:
                    assert abs(float(t["combined_mean"]) - v["mean"]) < 1e-7
                extended |= early != later
                if early < v["n"]:
                    v = unknown(key, v["n"], 1)
                else:
                    assert abs(float(t["first_mean"]) - v["mean"]) < 1e-7
            original.append(v)
        emit_table("forty", original, write)
        if extended:
            emit_table("forty-supplement", result, write)
        print("Original window", sum(int(r["complete"]) for r in original), "of", SIZE)
    else:
        assert not write


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--only", nargs="+", choices=[v.__name__ for v in SOURCES])
    args = p.parse_args()
    main(args.write, args.only)
