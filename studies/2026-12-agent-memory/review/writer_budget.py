"""A fixed-volume filing control. Neither the words nor delivery enter this calculation."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product
from math import comb

if __package__:
    from .portfolios import emit
    from .prediction import assess_writers, csv_text
    from .writer_frame import P, assignments, calendar, read, results
else:
    from portfolios import emit
    from prediction import assess_writers, csv_text
    from writer_frame import P, assignments, calendar, read, results

HORIZONS = (1, 5, 10)
KINDS = ("preserve", "revise")


def draw(n, marked, take):
    assert 0 <= marked <= n and 0 <= take <= n
    out = {
        i: comb(marked, i) * comb(n - marked, take - i)
        for i in range(max(0, take + marked - n), min(marked, take) + 1)
    }
    assert sum(out.values()) == comb(n, take)
    return out


def combine(blocks):
    distribution = {0: 1}
    mean = Fraction(0)
    total = 1
    for n, marked, take in blocks:
        step = draw(n, marked, take)
        updated = Counter()
        for i, a in distribution.items():
            for j, b in step.items():
                updated[i + j] += a * b
        distribution = updated
        total *= comb(n, take)
        mean += Fraction(marked * take, n)
    assert sum(distribution.values()) == total
    assert sum(k * v for k, v in distribution.items()) == mean * total
    return distribution, mean


def percent(weights, numerator):
    mass = sum(weights.values())
    count = 0
    for i in sorted(weights):
        count += weights[i]
        if 40 * count >= numerator * mass:
            return i
    raise AssertionError


def validate():
    for n in range(1, 9):
        for marked, take in product(range(n + 1), repeat=2):
            brute = Counter(sum(i < marked for i in v) for v in combinations(range(n), take))
            assert draw(n, marked, take) == brute
    w, m = combine([(3, 1, 1), (5, 2, 3), (2, 2, 0), (2, 1, 2)])
    assert w == {1: 2, 2: 13, 3: 12, 4: 3} and m == Fraction(38, 15)
    assert percent(w, 1) == 1 and percent(w, 39) == 4


def evidence(authors, pairs):
    hits = defaultdict(list)
    keys = set()
    for r in read(P / "site-reach.csv"):
        pair = r["id"], r["earlier"]
        assert pair not in keys and r["project"] == authors[pair[1]]["project"]
        keys.add(pair)
        code = pairs[pair]["assessment"] if pair in pairs else ""
        hits[pair[1]].append((r["opened"], r["id"], code))
    assert len(keys) == 19398 and hits.keys() == authors.keys() and pairs.keys() <= keys
    return {k: [code for _, _, code in sorted(v)] for k, v in hits.items()}


def subset(authors, paths, older, newer):
    for k, w in authors.items():
        if newer[k]["status"] in ("missing", "withheld", "no_site"):
            continue
        assert w["menu"] and older[k]["status"] != "no_site"
        for n in HORIZONS:
            if len(paths[k]) < n:
                continue
            later = paths[k][:n]
            yield dict(
                earlier=k,
                project=w["project"],
                horizon=n,
                sites=len(w["menu"]),
                events=w["events"],
                qwen=int(older[k]["status"] == "save"),
                opus=int(newer[k]["status"] == "save"),
                unassessed=later.count(""),
                preserve=later.count("preserve"),
                revise=later.count("revise"),
            )


def reference(rows, writer, target, horizon, stratify):
    selected = [r for r in rows if r["horizon"] == horizon]
    groups = defaultdict(list)
    for r in selected:
        groups[r["project"], stratify and r["sites"] > 1].append(r)
    blocks = []
    simple = 0
    for group in groups.values():
        n = len(group)
        take = sum(r[writer] for r in group)
        marked = sum(r[target] > 0 for r in group)
        blocks.append((n, marked, take))
        ranked = sorted(group, key=lambda r: (-r["sites"], -r["events"], r["earlier"]))
        simple += sum(r[target] > 0 for r in ranked[:take])
    observed = sum(r[writer] for r in selected if r[target] > 0)
    distribution, mean = combine(blocks)
    assert observed in distribution and simple in distribution
    return dict(
        writer=writer,
        target=target,
        horizon=horizon,
        match="sites" if stratify else "project",
        n=len(selected),
        groups=len(groups),
        saved=sum(r[writer] for r in selected),
        unknown=sum(r["unassessed"] > 0 for r in selected),
        positive=sum(r[target] > 0 for r in selected),
        actual=observed,
        flexible=sum(n for n, m, t in blocks if 0 < t < n),
        random=round(float(mean), 8),
        lower=percent(distribution, 1),
        upper=percent(distribution, 39),
        simple=simple,
        possible=max(distribution),
        minimum=min(distribution),
    )


def report(rows):
    return [
        reference(rows, *keys) for keys in product(("qwen", "opus"), KINDS, HORIZONS, (False, True))
    ]


def main(test, write):
    validate()
    authors, pairs, _, _ = calendar()
    a = assignments(authors)
    older = assess_writers(authors)
    paths = evidence(authors, pairs)
    if test:
        for divisor in (1, 2, 5, 899):
            newer = {
                k: dict(
                    status=(
                        q["state"]
                        if q["state"] != "enrolled"
                        else "save"
                        if q["seq"] % divisor == 0
                        else "skip"
                    )
                )
                for k, q in a.items()
            }
            mock = list(subset(authors, paths, older, newer))
            assert sum(r["horizon"] == 1 for r in mock) == 844
            assert len(report(mock)) == 24
        print("Checked exact reference draws, all horizons and simulated save volumes")
        return
    newer = results(authors, a)[0]
    source = json.loads((P / "author-results.json").read_text())["author"]
    rows = list(subset(authors, paths, older, newer))
    stats = report(rows)
    for r in stats:
        if r["writer"] == "opus" and r["match"] == "project":
            s = source["demand"][r["target"]][str(r["horizon"])]
            assert r["n"] == s["n"] and r["saved"] == s["saved"]
            assert r["positive"] == s["positive"] and r["actual"] == s["saved_positive"]
            assert abs(r["random"] - s["random_positive"]) < 1e-8
    emit(P / "author-horizons.csv", csv_text(rows), write)
    emit(P / "author-budget.csv", csv_text(stats), write)
    print("Matched filing controls", len(rows), len(stats))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--test", action="store_true")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    main(args.test, args.write)
