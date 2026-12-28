"""Paired effect sizes, family-adjusted intervals, exact sign checks and cost projections."""

import math
from collections import Counter
from fractions import Fraction
from statistics import mean, stdev

from scipy.stats import beta, binomtest, t


def direction(deltas):
    return dict(
        gained=sum(x > 0 for x in deltas),
        lost=sum(x < 0 for x in deltas),
        tied=sum(x == 0 for x in deltas),
    )


def flip(deltas):
    """Exact two-sided paired sign randomization for rational outcome fractions."""
    v = [Fraction(float(d)).limit_denominator(120) for d in deltas if d]
    if any(abs(a - b) > 1e-8 for a, b in zip(v, [x for x in deltas if x], strict=True)):
        raise ValueError("Expected small rational effects")
    scale = math.lcm(*(f.denominator for f in v))
    integers = [int(f * scale) for f in v]
    dist = {0: 1}
    for value in integers:
        new = Counter()
        for x, count in dist.items():
            new[x + value] += count
            new[x - value] += count
        dist = new
    observed = abs(sum(integers))
    return sum(freq for x, freq in dist.items() if abs(x) >= observed) / 2 ** len(integers)


def exact(successes, total, alpha=0.05):
    lo = 0.0 if not successes else float(beta.ppf(alpha / 2, successes, total + 1 - successes))
    hi = 1.0 if total == successes else float(beta.ppf(1 - alpha / 2, successes + 1, total - successes))
    return [lo, hi]


def estimate(deltas, alpha=0.05, *, bounded=True):
    n = len(deltas)
    if n < 2:
        raise ValueError("Need independent paired histories")
    avg = mean(deltas)
    sd = stdev(deltas)
    se = sd / math.sqrt(n)
    if sd:
        width = float(t.ppf(1 - alpha / 2, n - 1) * se)
        lo, hi = avg - width, avg + width
        prob = float(2 * t.sf(abs(avg) / se, n - 1))
        method = "paired t"
    elif bounded:
        # The interval for P(X differs from the common value) controls
        # maximum population displacement when all effects are identical.
        mass = 1 - (alpha / 2) ** (1 / n)
        lo, hi = avg - mass * (avg + 1), avg + mass * (1 - avg)
        method = "bounded constant"
        prob = 1.0 if avg == 0 else None
    else:
        lo = hi = prob = None
        method = "constant"
    return dict(
        n=n, mean=avg, sd=sd, alpha=alpha, lower=lo, upper=hi, p=prob, method=method, **direction(deltas)
    )


def contrast(pairs, alpha=0.05, *, groups=None, bounded=True):
    """Each record is (treatment, comparator). No repeated rows for fields or seeds."""
    d = [x - y for x, y in pairs]
    out = estimate(d, alpha, bounded=bounded)
    out.update(treatment=mean(x for x, y in pairs), comparator=mean(y for x, y in pairs))
    if bounded:
        if any(abs(x) > 1.000000001 for x in d):
            raise ValueError("Expected bounded fractions")
        out["sign_flip"] = flip(d)
        if all(v in (0, 1) for pair in pairs for v in pair):
            changes = out["gained"] + out["lost"]
            out["mcnemar"] = float(binomtest(out["gained"], changes).pvalue) if changes else 1.0
        # Maximum absolute change cannot exceed the probability of a
        # discordant pair. This remains informative at a ceiling or floor.
        m = out["gained"] + out["lost"]
        out["discordance_upper"] = float(beta.ppf(1 - alpha, m + 1, len(d) - m)) if m < len(d) else 1.0
    if groups is not None:
        if len(groups) != len(d):
            raise ValueError("Invalid groups")
        levels = sorted(set(groups))
        if len(levels) > 1:
            held = {str(k): mean(v for g, v in zip(groups, d, strict=True) if g != k) for k in levels}
            out["leave_out"] = held
            out["equal_groups"] = mean(
                mean(v for g, v in zip(groups, d, strict=True) if g == k) for k in levels
            )
    return out


def weighted(totals, cache=0.1, output=5, write=1.25):
    """A declared price scenario in units of one fresh input token. No billing assumptions."""
    return totals["input"] + write * totals["write"] + cache * totals["read"] + output * totals["output"]


def check():
    assert flip([1, -1, 0.5, -0.5]) == 1
    assert flip([1] * 7 + [0] * 3) == 2 / 128
    assert flip([0] * 10) == 1
    assert flip([0.5, -0.5, 0.5, 0.5]) == 0.625
    pairs = [(1, 0)] * 30 + [(0, 1)] * 23 + [(0, 0)] * 53 + [(1, 1)] * 81
    cmp = contrast(pairs)
    assert abs(cmp["sign_flip"] - cmp["mcnemar"]) < 1e-10
    assert abs(cmp["mean"] - 7 / 187) < 1e-10
    flat = contrast([(0, 0)] * 64, 0.025)
    assert flat["upper"] > 0 and flat["lower"] < 0
    assert 0.05 < flat["discordance_upper"] < 0.06
    assert weighted(dict(input=1, read=10, write=4, output=1)) == 12


if __name__ == "__main__":
    check()
