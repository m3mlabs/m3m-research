"""Plan paired binary comparisons. All rates are scenarios, never fitted to the small studies."""

import argparse
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.stats import binom

from native_lab.bundle import require

OUT = Path(__file__).resolve().parents[1] / "results/scale-power.json"
EFFECTS = [1, 2, 3, 5, 7, 10, 15, 20]
DISAGREEMENTS = [5, 10, 15, 20, 25, 30, 40, 50]
SIZES = [
    7,
    30,
    50,
    75,
    *range(100, 501, 25),
    *range(550, 1501, 50),
    *range(1600, 3001, 100),
    *range(3250, 6001, 250),
    *range(6500, 10001, 500),
    *range(11000, 20001, 1000),
    *range(22500, 50001, 2500),
]


@lru_cache(maxsize=4)
def boundaries(size, tests):
    """Largest count in the smaller discordant cell that still rejects equality."""
    if not isinstance(tests, int) or tests < 1 or not isinstance(size, int) or size < 1:
        raise ValueError("Need at least one comparison and one pair")
    m = np.arange(size + 1)
    cutoff = 0.05 / (2 * tests)
    critical = binom.ppf(cutoff, m, 0.5).astype(int)
    critical -= binom.cdf(critical, m, 0.5) > cutoff
    require(np.all(binom.cdf(critical, m, 0.5) <= cutoff), "Liberal boundary")
    require(np.all(binom.cdf(critical + 1, m, 0.5) > cutoff), "Unused tail")
    return m, critical


def power_matrix(sizes, disagree, effects, tests=4):
    """Unconditional probability of rejecting either way by the exact two-sided paired test."""
    if not 0 < disagree <= 1 or not effects or any(not abs(e) <= disagree for e in effects):
        raise ValueError("Impossible joint outcome probabilities")
    if not sizes or any(not isinstance(n, int) or n < 1 for n in sizes):
        raise ValueError("Need at least one pair")
    trials, critical = boundaries(max(sizes), tests)
    conditional = []
    for delta in effects:
        win = (disagree + delta) / (2 * disagree)
        conditional.append(
            binom.cdf(critical, trials, win) + binom.sf(trials - critical - 1, trials, win)
        )
    probabilities = np.stack(conditional)
    result = []
    for n in sizes:
        # The total number of unequal outcomes is itself random.
        m = trials[: n + 1]
        weights = binom.pmf(m, n, disagree)
        require(abs(float(weights.sum()) - 1) < 1e-9, "Invalid mixture")
        values = (probabilities[:, : n + 1] * weights).sum(axis=1)
        require(np.all((values >= -1e-10) & (values <= 1 + 1e-10)), "Invalid probability")
        result.append(np.clip(values, 0, 1))
    return np.stack(result).T


def table():
    values = {}
    for d in DISAGREEMENTS:
        effects = [e for e in EFFECTS if e <= d]
        matrix = power_matrix(SIZES, d / 100, [e / 100 for e in effects])
        values[str(d)] = {
            str(e): [round(float(p), 7) for p in row] for e, row in zip(effects, matrix, strict=True)
        }
    return dict(
        sizes=SIZES, disagreement=DISAGREEMENTS, effects=EFFECTS, tests=4, alpha=0.05, values=values
    )


def target(data, d, e, goal=0.8):
    """First displayed size from which every larger displayed size is also sufficient."""
    result = None
    for n, p in reversed(list(zip(data["sizes"], data["values"][str(d)][str(e)], strict=True))):
        if p < goal:
            break
        result = n
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    data = table()
    text = json.dumps(data, separators=(",", ":")) + "\n"
    if args.verify:
        require(OUT.read_text() == text, "New power table")
    else:
        OUT.write_text(text)
    for d, curves in data["values"].items():
        print(d, {e: target(data, d, e) for e in curves}, flush=True)
