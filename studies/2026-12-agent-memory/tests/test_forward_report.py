import json
import re
import unittest
from collections import Counter

from forward_lab.analysis import build
from forward_lab.report import interface, render


class StudyReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data, cls.sheets = build()
        cls.content = interface(data)
        cls.summary = data["report"]

    def test_each_conversation_included_once(self):
        c = self.content
        self.assertEqual(len(c["cases"]), 36)
        self.assertTrue(all(len(row["prior"]) == 20 for row in c["cases"]))
        counts = Counter()
        for row in self.sheets["usage"]:
            counts[row["stage"]] += row["sessions"]
        self.assertEqual(counts, dict(writers=72, crossover=36, readers=68, extended=18, wording=18))
        readers = [r["id"] for task in c["tasks"] for r in task["runs"]] + [r["id"] for r in c["wording"]]
        self.assertEqual(len(set(readers)), 104)
        self.assertEqual(len(readers) + counts["writers"] + counts["crossover"], self.summary["sessions"])
        self.assertEqual(self.summary["sessions"], 212)

    def test_summary_counts_and_assignment_reuse(self):
        stats = self.summary
        for arm, shared in [("usual", 22), ("asked", 10), ("checked", 2)]:
            a = stats["contrasts"]["all"][arm]
            self.assertEqual((a["baseline"], a["treated"], a["total"], a["shared"]), (20, 20, 22, shared))
        self.assertEqual(stats["readers"]["source"]["omit"], dict(runs=22, some=19, all=16))
        self.assertEqual(stats["readers"]["delivery"]["asked"]["seen"], 11)
        self.assertEqual(stats["contrasts"]["all"]["asked"]["losses"], 1)
        self.assertEqual(stats["contrasts"]["all"]["asked"]["wins"], 1)
        for row in self.sheets["paired"]:
            self.assertEqual(row["shared"], row["session"] == row["baseline"])

    def test_controlled_wording_uses_identical_locations(self):
        trials = self.content["wording"]
        self.assertEqual(len(trials), 18)
        spans = set()
        fixed = Counter()
        for r in trials:
            self.assertLess(r["bothBranches"], r["edit"])
            self.assertTrue(r["mechanism"]["submitted"]["nested"])
            self.assertEqual(r["shipped"]["summary"], "47 passed")
            fixed[r["arm"]] += r["mechanism"]["submitted"]["chained"]
            if r["arm"] == "omit":
                self.assertFalse(r["notes"])
                continue
            self.assertEqual(len(r["notes"]), 1)
            self.assertEqual(r["returns"][0]["timing"], "before")
            spans.add(json.dumps(r["notes"][0]["spans"], sort_keys=True))
        self.assertEqual(len(spans), 1)
        self.assertEqual(dict(fixed), dict(specific=5, general=0, omit=0))

    def test_abstentions_are_grounded_in_answers(self):
        self.assertEqual(len(self.sheets["abstentions"]), 37)
        for c in self.content["cases"]:
            for decision in (c["cross"], c["writers"]["asked"]):
                review = decision["abstained"]
                self.assertEqual(bool(review), not decision["notes"])
                if review:
                    self.assertEqual(decision["run"]["logged"], 0)
                    for k in ("statement", "basis"):
                        self.assertIn(review[k], decision["run"]["answer"])
        self.assertEqual(self.summary["abstentions"]["sonnet"], dict(local=16, clear=14, action=3, old=1))

    def test_report_distinguishes_diagnostics_from_attempts(self):
        c = self.content
        rows = [r for t in c["tasks"] for r in t["runs"]] + c["wording"]
        self.assertEqual(sum(bool(r["branch"]) for r in rows), 19)
        for r in rows:
            if r["branch"]:
                self.assertGreater(r["branch"]["position"], r["edit"])
        self.assertEqual(sum(bool(r["protections"]) for r in rows), 30)
        self.assertEqual(len(c["timeline"]), 41)

    def test_evidence_is_inert_and_round_trips(self):
        payload = {"answer": "</script><script>alert(1)</script> & café"}
        result = render(payload)
        self.assertNotIn("<script>alert(1)", result)
        self.assertEqual(json.loads(re.search(r'id="evidence">(.*?)</script>', result)[1]), payload)
