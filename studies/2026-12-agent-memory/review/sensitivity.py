"""Bounded independent means and exact group-flip sensitivities, without SciPy."""

import argparse
import collections
import csv
import io
import itertools
import math
import statistics
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "paper"
GRID = 1 << 31
PANELS = (
    "contracts",
    "handoff",
    "joined",
    "inline",
    "local",
    "direct",
    "strong",
    "triage",
    "field",
)
NUM = 16


def lower(increments, inv_alpha):
    """Outward rounding on a dyadic grid. X is expressed in integer twelfths."""
    n = len(increments)
    counts = collections.Counter(increments)
    assert counts and min(counts) >= 0 and max(counts) <= 12
    a, b = 0, GRID
    while b - a > 1:
        m = (a + b) // 2
        den = 32 * m * 12
        threshold = 32 * 2 * inv_alpha * pow(den, n)
        total = 0
        for k in range(1, 33):
            # 1 - k/32 + (k/32) * (v/12) / (m/GRID)
            product = 1
            for v, c in counts.items():
                product *= pow((32 - k) * m * 12 + k * v * GRID, c)
            total += product
            if total > threshold:
                break
        if total > threshold:
            a = m
        else:
            b = m
    return 2 * a / GRID - 1


def bounds(d, inv_alpha):
    x = [6 + round(6 * v) for v in d]
    assert all(abs(a - 6 - 6 * b) < 1e-8 for a, b in zip(x, d))
    return lower(x, inv_alpha), -lower([12 - y for y in x], inv_alpha)


def group_check(d, group):
    assert len(d) == len(group)
    values = collections.defaultdict(list)
    for v, k in zip(d, group):
        code = round(v * 6)
        assert abs(code - 6 * v) < 1e-8
        values[k].append(code)
    assert 2 <= len(values) <= 8
    t = [sum(v) for v in values.values()]
    target = abs(sum(t))
    deviations = [
        abs(sum(x * y for x, y in zip(t, signs)))
        for signs in itertools.product((-1, 1), repeat=len(t))
    ]
    remove = [(sum(t) - sum(v)) / (6 * (len(d) - len(v))) for v in values.values()]
    return dict(
        groups=len(t),
        positive=sum(v > 0 for v in t),
        negative=sum(v < 0 for v in t),
        tied=t.count(0),
        grouped_tail=sum(z >= target for z in deviations) / len(deviations),
        equal_weight=statistics.fmean(statistics.fmean(v) / 6 for v in values.values()),
        drop_min=min(remove),
        drop_max=max(remove),
    )


def panel(name, family=NUM):
    cells = collections.defaultdict(list)
    with (BASE / (name + "-effects.csv")).open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("question"):
                code = r["question"]
                # The six within-retention comparisons on the three-arm subset
                # are diagnostic and overlap the three main hypotheses.
                if name == "contracts" and code.startswith(("full_", "gap_")):
                    assert code in {
                        prefix + "_" + arms
                        for prefix in ("full", "gap")
                        for arms in ("old_archive", "current_old", "current_archive")
                    }
                    continue
                key = r["domain"]
            elif name == "field":
                code = "F"
                key = r["project"]
            elif r["treatment"] == "summary":
                code = name + "-" + r["comparator"]
                key = r["project"]
            else:
                continue
            cells[code].append((r["id"], float(r["delta"]), key))
    assert len(cells) == {"contracts": 3, "joined": 1, "inline": 1, "field": 1}.get(name, 2)
    for code, group in cells.items():
        ids, d, g = zip(*sorted(group))
        target = {"A1": 128, "B": 96, "F": 59, "A2": 64, "H1": 64, "H2": 64, "C": 64, "S": 64}
        assert len(ids) == len(set(ids)) == target.get(code, 114 if name == "triage" else 167)
        alpha = {"contracts": 60, "inline": 20, "joined": 20, "field": 20}.get(name, 40)
        lo, hi = bounds(d, alpha)
        a, b = bounds(d, family * 20)
        point = statistics.fmean(d)
        assert a <= lo <= point <= hi <= b
        yield dict(
            panel=name,
            comparison=code,
            n=len(ids),
            mean=point,
            alpha=1 / alpha,
            lower=lo,
            upper=hi,
            joint_lower=a,
            joint_upper=b,
            **group_check(d, g),
        )


def write(panels):
    data = [r for name in panels for r in panel(name)]
    if tuple(panels) == PANELS:
        assert len(data) == NUM
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(data[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    if tuple(panels) == PANELS:
        dest = BASE / "bounded.csv"
        if dest.exists():
            with dest.open(newline="") as f:
                earlier = list(csv.DictReader(f))
            assert len(data) == len(earlier)
            for r, old in zip(data, earlier):
                for k, v in r.items():
                    assert str(v) == old[k] or (
                        isinstance(v, float) and abs(v - float(old[k])) < 1e-12
                    )
        else:
            dest.write_text(out.getvalue(), encoding="utf-8")
    print(out.getvalue(), end="")


def check():
    for n in (1, 3, 5, 11, 21, 64, 167):
        lo, hi = bounds([0] * n, 40)
        assert lo < 0 < hi and lo == -hi
        assert bounds([1] * n, 20)[1] == 1
        assert bounds([-1] * n, 20)[0] == -1
        x = [1 if j % 3 == 0 else -0.5 if j % 3 == 1 else 0 for j in range(n)]
        assert bounds(x, 40) == tuple(-v for v in reversed(bounds([-y for y in x], 40)))
    # Brute-force coverage of a heterogeneous product distribution. Every draw
    # is +1 or -1, with a separate success probability for each observation.
    for n in (4, 8, 11):
        windows = [bounds([1] * k + [-1] * (n - k), 20) for k in range(n + 1)]
        for p, q in ((0.05, 0.3), (0.77, 0.9), (0.15, 0.73), (0.99, 0.99)):
            probs = [p if i % 3 else q for i in range(n)]
            mu = 2 * statistics.fmean(probs) - 1
            fail = 0
            for outcome in itertools.product((0, 1), repeat=n):
                left, right = windows[sum(outcome)]
                if not left <= mu <= right:
                    fail += math.prod(v if hit else 1 - v for v, hit in zip(probs, outcome))
            assert fail <= 0.05
    example = group_check([1, 1, 0.5, 1], [1, 1, 2, 3])
    assert example["grouped_tail"] == 0.25 and example["drop_max"] == 1
    print("Checked reflection, endpoints, grouped signs and exact small sample coverage")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Use normal assertion settings")
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--only", choices=PANELS, nargs="+")
    a = p.parse_args()
    check() if a.check else write(a.only or PANELS)
