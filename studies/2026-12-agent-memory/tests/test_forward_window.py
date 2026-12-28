import unittest

from field_lab.calendar import WINDOW
from forward_lab.window import follow


def event(sha, t, path):
    return dict(sha=sha, stamp=t, paths=[path], title=sha)


class TestWindow(unittest.TestCase):
    def test_overlapping_windows_and_date_boundary(self):
        rows = [
            event("first", 1, "a"),
            event("second", 2, "b"),
            event("third", 2, "b"),
            event("fourth", 1 + WINDOW, "a"),
            event("fifth", 2 + WINDOW, "c"),
            event("last", 3 + WINDOW, "b"),
        ]
        pairs = list(follow(rows, {2: "first", 3: "second"}))
        self.assertEqual([r["commit"] for r in pairs], ["second", "third", "fourth", "fifth"])
        self.assertEqual([r["prior"] for r in pairs], [[2], [2, 3], [2, 3], [3]])
        self.assertEqual([r["shared"] for r in pairs], [[], [3], [2], []])

    def test_missing_origin_and_short_observation_rejected(self):
        rows = [event("one", 10, "a"), event("two", 20, "b")]
        with self.assertRaises(ValueError):
            list(follow(rows, {1: "one"}))
        with self.assertRaises(ValueError):
            list(follow(rows, {1: "missing"}))
