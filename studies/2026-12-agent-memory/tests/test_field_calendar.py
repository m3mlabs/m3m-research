"""Tests for selecting earlier work without consulting its future."""

import csv
import json
import unittest
from pathlib import Path

from field_lab.calendar import END, START, WINDOW, choose, counts, follow, revise

FILES = Path(__file__).resolve().parents[1] / "results"


class CalendarTests(unittest.TestCase):
    def test_moves_and_later_removal(self):
        before = {2: "base", 5: "previous", 9: "base"}
        after, removals = revise(before, b"@@ -0,0 +1,2 @@\n@@ -4,2 +6 @@\n@@ -7 +7,0 @@", "new")
        self.assertEqual(removals, [("previous", 5)])
        self.assertEqual(after, {1: "new", 2: "new", 4: "base", 6: "new", 9: "base"})

    def test_replace_then_delete_does_not_credit_a_superseded_author(self):
        rows = follow(
            "django",
            {"x": (START, "alice"), "y": (START + 10, "alice"), "z": (START + 20, "bob")},
            {
                "x": {"a": b"@@ -0,0 +1 @@"},
                "y": {"a": b"@@ -1 +1 @@"},
                "z": {"a": b"@@ -1 +0,0 @@"},
            },
        )
        self.assertEqual(rows[0]["first_line"], "y")
        self.assertFalse(rows[0]["different_author"])
        self.assertTrue(rows[1]["different_author"])
        self.assertEqual(rows[2]["added"], 0)

    def test_window_includes_last_second(self):
        for extra in (0, 1):
            earlier = END - 1
            rows = follow(
                "pytest",
                {"a": (earlier, "1"), "b": (earlier + WINDOW + extra, "2")},
                {"a": {"file": b"@@ -0,0 +1 @@"}, "b": {"file": b"@@ -1 +0,0 @@"}},
            )
            self.assertEqual(len(rows), 1)
            self.assertEqual(bool(rows[0]["first_line"]), not extra)

    def test_shared_file_is_not_shared_line(self):
        rows = follow(
            "black",
            {"a": (START, "1"), "b": (START + 10, "2")},
            {"a": {"p": b"@@ -0,0 +1 @@"}, "b": {"p": b"@@ -1,0 +2 @@"}},
        )
        self.assertEqual(rows[0]["first_file"], "b")
        self.assertEqual(rows[0]["first_line"], "")

    def test_invalid_hunks(self):
        with self.assertRaises(ValueError):
            revise({}, b"@@ -1,0 +3 @@", "broken")

    def test_frozen_denominators_and_blind_draw(self):
        with (FILES / "field-calendar.csv").open() as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            for k in ("files", "added"):
                r[k] = int(r[k])
            r["different_author"] = r["different_author"] == "True"
            if r["first_line"]:
                self.assertTrue(r["added"] and r["first_file"])
        stats = counts(rows)
        self.assertEqual(
            [
                sum(r[k] for r in stats.values())
                for k in ("total", "production", "added", "same_path", "edited_line", "new_author")
            ],
            [1863, 781, 767, 687, 212, 155],
        )
        only_past = [dict(project=r["project"], commit=r["commit"], files=r["files"]) for r in rows]
        sample = choose(list(reversed(only_past)))
        self.assertEqual(sample, json.loads((FILES / "field-sample.json").read_text()))
        self.assertEqual(len(sample), 36)
        self.assertEqual(sum(r["production"] for r in sample), 24)
        self.assertEqual({r["project"] for r in sample}, {"flask", "click", "black"})
        for r in sample:
            self.assertEqual(set(r), {"project", "commit", "production"})
