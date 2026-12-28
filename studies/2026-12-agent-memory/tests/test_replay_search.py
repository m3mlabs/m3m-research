import unittest
from unittest.mock import patch

from replay_lab.search import measure, random_hit, report, retrieve


class RankingTests(unittest.TestCase):
    def test_query_does_not_include_hidden_information(self):
        prior = [dict(landing="first", id="a", available=1), dict(landing="last", id="b", available=2)]
        files = {
            "request.txt": "later",
            "discussion.txt": "later",
            "worklog/first.txt": "key",
            "worklog/last.txt": "later",
        }
        events = {
            "target": [dict(kind="issue", title="key", body="words"), dict(kind="pr", body="later")]
        }
        with patch("replay_lab.search.archive", return_value=(files, prior)):
            row = retrieve(dict(id="target", paths=["later"]), [], events)
        self.assertEqual(row["bm25"], ["a", "b"])
        self.assertEqual(row["recent"], ["b", "a"])

    def test_multiple_lines_vote_once_and_counts_match(self):
        row = dict(id="c", n=3, bm25=["a", "b", "f"], recent=["b", "f", "a"])
        lead = dict(id="c", repo="r", witnesses=[dict(previous="a")] * 3)
        audit = dict(id="c", archive_tasks=3, partition="screen", prompt_refs=[])
        scored = measure(row, lead, audit)
        self.assertEqual((scored["targets"], scored["bm25"], scored["recent"]), (1, 1, 3))
        for key, change in (("id", "d"), ("recent", ["a", "b"]), ("bm25", ["a", "b", "f", "a"])):
            with self.assertRaises(ValueError):
                measure(dict(row, **{key: change}), lead, audit)
        self.assertEqual(report([scored])["all"]["5"]["n"], 0)

    def test_depths_projects_and_exact_expectation(self):
        r = dict(
            archive=20, targets=1, project="x", bm25=1, recent=12, partition="screen", explicit=False
        )
        rows = [r, r, dict(r, project="y", bm25=10, recent=4, explicit=True), dict(r, targets=0)]
        primary = report(rows)["all"]["5"]
        self.assertEqual(primary["n"], 3)
        self.assertEqual(primary["bm25"], 2)
        self.assertEqual(primary["project_bm25"], 0.5)
        self.assertEqual(primary["random_expected"], 0.75)
        self.assertEqual(primary["both"], 0)
        self.assertAlmostEqual(random_hit(5, 2, 2), 0.7)
        self.assertEqual(random_hit(5, 2, 10), 1)
