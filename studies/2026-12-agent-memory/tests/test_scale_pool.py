import unittest
from collections import Counter

from scale_lab.audit import legs
from scale_lab.pool import DAY, code, load, period, qualifies, summarize, transform


class Pool(unittest.TestCase):
    def test_calendar_boundaries(self):
        self.assertIsNone(period("2020-12-31", ""))
        self.assertEqual(period("2021-01-01", ""), "older")
        self.assertEqual(period("2024-01-01", ""), "set_aside")
        self.assertEqual(period("2025-06-30", ""), "set_aside")
        self.assertEqual(period("2025-07-01", ""), "recent")
        self.assertIsNone(period("2026-10-01", ""))
        for n, ok in [(7 * DAY - 1, False), (7 * DAY, True), (365 * DAY, True), (365 * DAY + 1, False)]:
            self.assertEqual(qualifies(n, 0), ok)
        self.assertFalse(code("src/blackd/__init__.py", ("src/black/", "black.py")))

    def test_hunks_only_transfer_their_own_witness(self):
        prior = {1: ("a", "", 0), 3: ("b", "", 0)}
        patch = b"@@ -1 +1,2 @@\n-old\n+kept\n+   \n@@ -3 +4 @@\n-older\n+hi\n"
        times = {"a": 1, "b": 11 * DAY, "c": 12 * DAY, "d": 40 * DAY}
        recent, hits = transform(prior, patch, "c", times)
        self.assertEqual(hits, [("a", 1, "", 0)])
        self.assertEqual(recent, {1: ("c", "a", 1), 4: ("c", "", 0)})
        _, hits = transform(recent, b"@@ -1,4 +0,0 @@\n-kept\n-\n-\n-hi\n", "d", times)
        self.assertEqual(hits, [("c", 1, "a", 1), ("c", 4, "", 0)])

    def test_a_move_without_removal_is_not_a_new_witness(self):
        new, hits = transform({2: ("a", "", 0)}, b"@@ -0,0 +1 @@\n+other\n", "b", {"a": 0, "b": 30 * DAY})
        self.assertFalse(hits)
        self.assertEqual(new[3], ("a", "", 0))

    def test_frozen_counts(self):
        items = load()
        self.assertEqual(
            Counter(r["period"] for r in items), {"older": 2941, "recent": 1136, "set_aside": 1180}
        )
        self.assertEqual(sum(1 for _ in legs(items)), 2508)
        self.assertTrue(all(not r["older"] or r["prior"] for r in items))
        self.assertTrue(all(not r["prior"] or r["prior_files"] for r in items))
        totals = summarize(items)["recent"]["total"]
        self.assertEqual(
            [totals[k] for k in ["changes", "tests", "same_line", "three_step"]], [1136, 773, 393, 112]
        )
