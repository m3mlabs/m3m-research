import json
import math
import unittest

from scale_lab.power import OUT, power_matrix, target


def exhaustive(n, disagreement, effect, tests):
    # Sum the multinomial probability of each ordered tally independently.
    result = []
    win = (disagreement + effect) / 2
    loss = (disagreement - effect) / 2
    for w in range(n + 1):
        for losses in range(n + 1 - w):
            m = w + losses
            null_count = sum(math.comb(m, k) for k in range(min(w, losses) + 1))
            if 40 * tests * null_count <= 2**m:
                mass = (
                    math.comb(n, w)
                    * math.comb(n - w, losses)
                    * win**w
                    * loss**losses
                    * (1 - disagreement) ** (n - m)
                )
                result.append(mass)
    return math.fsum(result)


class MatchedDesign(unittest.TestCase):
    def test_small_discrete_null_and_both_directions(self):
        for n in [1, 7, 8, 17, 30, 61]:
            for d in [0.25, 0.5, 1.0]:
                for comparisons in (1, 4):
                    effects = [-d, -0.1, 0, 0.1, d]
                    p = power_matrix([n], d, effects, tests=comparisons)
                    for e, row in zip(effects, p, strict=True):
                        self.assertAlmostEqual(row[0], exhaustive(n, d, e, comparisons), places=12)
                    self.assertLessEqual(p[2, 0], 0.05 / comparisons)
                    self.assertAlmostEqual(p[1, 0], p[3, 0])

    def test_planning_scenarios(self):
        data = json.loads(OUT.read_text())
        self.assertEqual(target(data, 20, 5), 950)
        self.assertEqual(target(data, 20, 3), 2600)
        self.assertEqual(target(data, 25, 10), 300)
        self.assertIsNone(target(data, 50, 1))
        for d, e in [(20, 5), (25, 10), (30, 3)]:
            for n in [30, 300, 1000, 2600]:
                p = power_matrix([n], d / 100, [e / 100])[0, 0]
                self.assertAlmostEqual(p, data["values"][str(d)][str(e)][data["sizes"].index(n)])

    def test_impossible_inputs(self):
        for args in [([100], 0.05, [0.1]), ([0], 0.4, [0.2]), ([25], 0, [0]), ([100], 0.4, [0], 0)]:
            with self.assertRaises(ValueError):
                power_matrix(*args)
