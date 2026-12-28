import unittest

from log_lab.discussion import dated, inventory, references
from log_lab.frame import parse_pr, production, read


class Discussion(unittest.TestCase):
    def test_only_unambiguous_pr(self):
        self.assertEqual(parse_pr("Merge pull request #1380 from branch"), 1380)
        self.assertEqual(parse_pr("Fix #1345 (#1380)"), 1380)
        self.assertIsNone(parse_pr("Tweak (#1380) (#1391)"))
        self.assertIsNone(parse_pr("Fix #1380"))
        self.assertTrue(production("src/_pytest/config/__init__.py", "pytest"))
        self.assertFalse(production("testing/test_config.py", "pytest"))

    def test_one_hop(self):
        self.assertEqual(
            references(
                "python-attrs/attrs",
                "From #123 and https://github.com/python-attrs/attrs/issues/1571 but other/repo#500",
            ),
            {123, 1571},
        )

    def test_editorial_vs_administrative_timestamps(self):
        old = "2024-02-16T00:00:00Z"
        new = "2024-03-16T00:00:00Z"
        e = dict(body="a limit", kind="description", bot=False)
        self.assertEqual(dated(e, old, None, old), "in")
        self.assertEqual(dated(e, old, new, old), "revised")
        self.assertEqual(dated(e, new, None, old), "late")
        self.assertEqual(dated(dict(e, kind="comment"), old, None, old), "unknown")
        self.assertEqual(dated(dict(e, bot=True), old, old, old), "bot")
        self.assertEqual(dated(dict(e, body="  "), old, old, old), "blank")
        self.assertEqual(dated(e, None, None, new), "unknown")

    def test_dated_index(self):
        data = read("sources")
        self.assertEqual(data, inventory(data["rows"]))
        self.assertEqual(data["counts"]["primary"]["in"], 337)
        self.assertEqual(data["counts"]["linked"]["in"], 177)
        rows = read("frame")["rows"]
        self.assertEqual(len(rows), 36)
        for r, m in zip(rows, data["rows"], strict=True):
            for d in m["documents"]:
                self.assertNotIn("body", d)
                self.assertTrue(d["url"].startswith("https://github.com/" + r["repo"] + "/"))
                if d["status"] == "in":
                    self.assertLessEqual(d["created"], m["cutoff"])
                    self.assertLessEqual(d["edited"] or "", m["cutoff"])
