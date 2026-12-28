import unittest
from collections import Counter

from log_lab.frame import read
from log_lab.returns import collect, judgments, key
from log_lab.window import ids, read_calendar


class ReturnScreen(unittest.TestCase):
    def test_denominators(self):
        data = read("followup")
        calendar = read_calendar()
        self.assertEqual(collect(calendar), data["counts"])
        self.assertEqual(collect(calendar)["within"], 6326)
        self.assertEqual(len(calendar), len({r["commit"] for r in calendar}))
        self.assertEqual(sum(len(ids(r["selection"]) | ids(r["signal"])) for r in calendar), 511)
        self.assertEqual(len(judgments()), 36)
        self.assertEqual([int(s["case"]) for s in judgments()], list(range(1, 37)))
        self.assertEqual(data["events"], 837)
        self.assertEqual(
            Counter(s["grade"] for s in judgments()), dict(direct=5, analogy=2, check=1, miss=25, none=3)
        )

    def test_sensitivity_excludes_previous_filters(self):
        calendar = {key(r): r for r in read_calendar()}
        data = read("followup")
        for i, keys in data["extra"].items():
            self.assertEqual(len(set(keys)), 3)
            for k in keys:
                r = calendar[k]
                self.assertIn(int(i), ids(r["within"]) - ids(r["selection"]) - ids(r["signal"]))
        group = data["returns"]
        self.assertEqual(len({r["commit"] for r in group}), 8)
        direct = [r for r in group if r["grade"] == "direct"]
        self.assertEqual([r["case"] for r in direct if not r["shared_selection"]], [21, 29])
        self.assertEqual([r["case"] for r in direct if r["level"] == "thread"], [36])
        self.assertEqual([r["case"] for r in direct if not r["signal"]], [29])
        self.assertTrue(all(0 <= r["hours"] <= 180 * 24 for r in group))
