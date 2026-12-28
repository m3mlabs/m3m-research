import unittest

from forward_lab.analysis import decoded
from forward_lab.archive import OUT


class RegressionTransfer(unittest.TestCase):
    def test_behavior_on_every_mainline_change(self):
        series = decoded(OUT, "regressions")["timeline"]
        self.assertEqual([r["step"] for r in series], list(range(-1, 40)))
        self.assertEqual(len({r["commit"] for r in series}), len(series))
        for r in series:
            self.assertEqual(r["nested"], r["step"] in (-1, 39))
            self.assertEqual(r["chained"], r["nested"])
            self.assertEqual(r["cleanup"], r["step"] >= 0)
        self.assertEqual(len({r["tests"] for r in series[1:-1]}), 1)
        self.assertEqual(len({r["file"] for r in series[1:-1]}), 2)

    def test_tests_actually_reject_the_broken_variant(self):
        rows = decoded(OUT, "regressions")["proposals"]
        swaps = decoded(OUT, "mechanism")["submissions"]
        self.assertEqual(set(rows), set(swaps))
        detected = 0
        for key, r in rows.items():
            self.assertFalse(r["submitted"]["failures"])
            self.assertTrue(r["parent"]["failures"])
            self.assertTrue(r["chain"]["failures"])
            if r["toggled"]["failures"]:
                self.assertTrue(swaps[key]["submitted"]["chained"])
                self.assertFalse(r["both"]["failures"])
                detected += 1
            self.assertEqual(
                set(r["nested"]["failures"]) - set(r["both"]["failures"]), set(r["toggled"]["failures"])
            )
        self.assertEqual(detected, 3)
