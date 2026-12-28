"""Post hoc tests for length rejections and incomplete historical ascertainment."""

import argparse
from collections import Counter
from fractions import Fraction
from itertools import product

if __package__:
    from .writer_budget import (
        HORIZONS,
        KINDS,
        P,
        assess_writers,
        assignments,
        calendar,
        csv_text,
        emit,
        evidence,
        reference,
        results,
        subset,
    )
    from .writer_spacing import rejected
else:
    from writer_budget import (
        HORIZONS,
        KINDS,
        P,
        assess_writers,
        assignments,
        calendar,
        csv_text,
        emit,
        evidence,
        reference,
        results,
        subset,
    )
    from writer_spacing import rejected


def uncertainty(rows, target, writer):
    """Only unassessed pairs on releases with no known hit can change a hit indicator.

    Within a project one additional hit contributes the writer's decision minus
    its project save rate to the difference against a budget-matched draw.
    """
    n = Counter(r["project"] for r in rows)
    selected = Counter(r["project"] for r in rows if r[writer])

    def weight(r):
        return r[writer] - Fraction(selected[r["project"]], n[r["project"]])

    baseline = sum((weight(r) for r in rows if r[target]), Fraction(0))
    eligible = [r for r in rows if r["unassessed"] and not r[target]]
    gain = sorted([weight(r) for r in eligible if weight(r) > 0], reverse=True)
    loss = [weight(r) for r in eligible if weight(r) < 0]
    max_gap = baseline + sum(gain)
    min_gap = baseline + sum(loss)
    assert min_gap <= baseline <= max_gap
    running = baseline
    need = 0 if running > 0 else None
    for i, v in enumerate(gain, 1):
        if need is not None:
            break
        running += v
        if running > 0:
            need = i
    assert (max_gap <= 0) == (need is None)
    return dict(
        uncertain_saved=sum(r[writer] for r in eligible),
        uncertain_other=sum(1 - r[writer] for r in eligible),
        gap=round(float(baseline), 8),
        minimum_gap=round(float(min_gap), 8),
        maximum_gap=round(float(max_gap), 8),
        to_positive=need,
    )


def sensitivity(rows, writer, target, horizon):
    group = [r for r in rows if r["horizon"] == horizon]
    base = reference(group, writer, target, horizon, False)
    bounds = uncertainty(group, target, writer)
    assert abs(base["actual"] - base["random"] - bounds["gap"]) < 1.1e-8
    passed = Counter(r["decision"] for r in group if r[target])
    assert base["positive"] == sum(passed.values())
    return dict(
        **base,
        **bounds,
        known_saved=passed["save"],
        known_too_long=passed["format"],
        known_skipped=passed["skip"],
        assessed=sum(horizon - r["unassessed"] for r in group),
    )


def test():
    # Brute force all ways of labeling the unobserved pairs on a toy frame.
    records = [
        dict(project=q, w=s, preserve=y, unassessed=u)
        for q, s, y, u in [
            ("a", 1, 0, 1),
            ("a", 0, 1, 0),
            ("a", 0, 0, 1),
            ("b", 1, 0, 1),
            ("b", 1, 1, 1),
        ]
    ]
    out = uncertainty(records, "preserve", "w")
    diffs = []
    for extra in product([0, 1], repeat=4):
        it = iter(extra)
        actual = 0
        expected = Fraction(0)
        for r in records:
            hit = max(r["preserve"], next(it) if r["unassessed"] else 0)
            actual += hit * r["w"]
            expected += hit * (Fraction(1, 3) if r["project"] == "a" else 1)
        diffs.append((round(float(actual - expected), 8), sum(extra)))
    assert min(d for d, _ in diffs) == out["minimum_gap"]
    assert max(d for d, _ in diffs) == out["maximum_gap"]
    assert min(count for d, count in diffs if d > 0) == out["to_positive"] == 1


def main(write):
    test()
    rejected(None, False)
    authors, pairs, _, _ = calendar()
    newer = results(authors, assignments(authors))[0]
    paths = evidence(authors, pairs)
    rows = list(subset(authors, paths, assess_writers(authors), newer))
    for r in rows:
        status = newer[r["earlier"]]["status"]
        assert status in {"skip", "save", "format"}
        r.update(intent=int(status != "skip"), decision=status)
        assert r["intent"] >= r["opus"]
    audit = [sensitivity(rows, *keys) for keys in product(("opus", "intent"), KINDS, HORIZONS)]
    emit(P / "author-intent.csv", csv_text(audit), write)
    for r in audit:
        if r["horizon"] == 5:
            print(r)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
