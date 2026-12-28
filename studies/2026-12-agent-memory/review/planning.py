"""Prospective size examples. No trial data, inference about observed power or stopping rule."""

import argparse
import csv
from functools import lru_cache
from io import StringIO
from math import comb, fsum, isclose
from pathlib import Path

SIZES = (100, 250, 500, 1000, 2000, 3000, 5000, 10000, 15000, 25000)
SPLITS = (5, 10, 20)
EFFECTS = (0, 1, 2, 5)
OUT = Path(__file__).resolve().parents[1] / "paper" / "future-precision.csv"


@lru_cache(None)
def thresholds(n):
    """Largest k with Pr{Bin(m, 1/2) <= k} <= 1/40, for m=0 through n."""
    k, cdf, atom = -1, 0, 0
    limits = [k]
    for m in range(n):
        nxt = 1 if k < 0 else atom * (m - k) // (k + 1)
        # Adding one discordance can increase the critical k by at most one.
        up = (2 * cdf + nxt) * 40 <= 1 << (m + 1)
        cdf = 2 * cdf + (nxt if up else -atom)
        atom = atom + (nxt if up else atom * k // (m + 1 - k))
        k += up
        limits.append(k)
        if m < 100:
            assert atom == (0 if k < 0 else comb(m + 1, k))
            assert cdf == sum(comb(m + 1, j) for j in range(k + 1))
            assert 40 * cdf <= 1 << (m + 1) < 40 * (cdf + comb(m + 1, k + 1))
    return limits


def tails(n, p):
    """Conditional rejection probability in the lower tail, updated one trial at a time."""
    cdf = atom = 0.0
    k = -1
    yield cdf
    for m, limit in enumerate(thresholds(n)[1:]):
        if limit > k:
            nxt = (
                (1 - p) ** m
                if k < 0
                else (0 if p == 1 else atom * (m - k) * p / ((k + 1) * (1 - p)))
            )
            cdf += (1 - p) * nxt
            atom = (1 - p) * nxt + p * atom
        else:
            cdf -= p * atom
            atom *= (1 - p) * (m + 1) / (m + 1 - k)
        k = limit
        assert -1e-9 <= cdf <= 1 + 1e-9
        yield max(0.0, min(1.0, cdf))


@lru_cache(None)
def masses(n, q):
    """Probability of m discordances in n pairs, scaled from the mode."""
    peak = int((n + 1) * q)
    v = [0.0] * (n + 1)
    v[peak] = 1.0
    for i in range(peak, n):
        v[i + 1] = v[i] * (n - i) * q / ((i + 1) * (1 - q))
    for i in range(peak, 0, -1):
        v[i - 1] = v[i] * i * (1 - q) / ((n - i + 1) * q)
    total = fsum(v)
    assert isclose(fsum(i * x for i, x in enumerate(v)) / total, n * q, rel_tol=1e-11)
    return [x / total for x in v]


def design():
    n = max(SIZES)
    for q in SPLITS:
        for effect in EFFECTS:
            p = (q + effect) / (2 * q)
            both = [a + b for a, b in zip(tails(n, p), tails(n, 1 - p))]
            for m in range(101):
                k = thresholds(n)[m]
                expected = fsum(
                    comb(m, j) * p**j * (1 - p) ** (m - j)
                    for j in range(m + 1)
                    if j <= k or j >= m - k
                )
                assert isclose(both[m], expected, abs_tol=1e-10)
            for jobs in SIZES:
                power = fsum(x * y for x, y in zip(both, masses(jobs, q / 100)))
                assert -1e-12 <= power <= 1 + 1e-10
                if effect == 0:
                    assert power <= 0.05
                yield dict(
                    pairs=jobs,
                    discordance_pct=q,
                    gain_points=effect,
                    reject=round(min(power, 1.0), 8),
                )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    cases = list(design())
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(cases[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(cases)
    if args.write and not OUT.exists():
        OUT.write_bytes(buf.getvalue().encode())
    assert OUT.read_bytes() == buf.getvalue().encode()
    for q in SPLITS:
        print(
            q,
            {
                d: next(
                    (
                        r["pairs"]
                        for r in cases
                        if r["discordance_pct"] == q
                        and r["gain_points"] == d
                        and r["reject"] >= 0.90
                    ),
                    None,
                )
                for d in EFFECTS[1:]
            },
        )


if __name__ == "__main__":
    main()
