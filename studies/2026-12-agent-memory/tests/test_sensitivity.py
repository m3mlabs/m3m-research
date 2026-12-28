import math
import unittest
from itertools import product

from memory_lab.run import SEEDS
from memory_lab.sensitivity import compare, cost_range, resample


class Sensitivity(unittest.TestCase):
    def test_paired_time_includes_failures_and_flags_zero_denominators(self):
        old = [(3000, 0), (1000, 2)]
        new = [(1500, 1), (1500, 1)]
        a = cost_range(old, new)
        self.assertEqual(a, dict(saved_percent=25, central_range=[-200, 25], undefined=1, samples=4))
        self.assertIsNone(cost_range([(1, 0)], [(1, 1)])["central_range"])
        self.assertEqual(cost_range(old, old)["central_range"], [0, 0])
        with self.assertRaises(ValueError):
            cost_range(new, old[:-1])

    def test_joint_resampling_matches_ordered_enumeration(self):
        old = [(100, 1), (100, 2), (500, 1), (40, 1)]
        new = [(200, 2), (50, 2), (600, 1), (40, 3)]
        vals = []
        for draw in product(range(4), repeat=4):

            def ratio(group):
                return sum(group[i][0] for i in draw) / sum(group[i][1] for i in draw)

            vals.append(100 * (1 - ratio(new) / ratio(old)))
        vals.sort()
        self.assertEqual(cost_range(old, new)["central_range"], [round(vals[i], 3) for i in (6, 249)])

    def test_repeated_elements_keep_multiplicity(self):
        v = [-2, 0, 0, 1, 1, 1]
        ordered = sorted(sum(x) for x in product(v, repeat=len(v)))
        self.assertEqual(resample(v), [ordered[math.ceil(len(ordered) * p) - 1] for p in (0.025, 0.975)])
        self.assertEqual(resample([0] * 8), [0, 0])

    def test_receivers_stay_together(self):
        data = {}
        for c in ["legacy", "upgrade", "quota"]:
            for i, s in enumerate(SEEDS, 1):
                data["A", c, i] = dict(seed=s, saved=False)
                data["B", c, i] = dict(seed=s, saved=c != "quota")
        result = compare(data, "A", "B", ["legacy", "upgrade", "quota"], "saved")
        self.assertEqual(result["by_block"], [2] * 8)
        self.assertEqual(result["central_range"], [16, 16])
        self.assertEqual(result["omit"]["receivers"], dict(n=8, delta=0))
        self.assertEqual(result["omit"]["quota"], dict(n=16, delta=16))
