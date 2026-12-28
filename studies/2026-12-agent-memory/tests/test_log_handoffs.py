import unittest
from collections import Counter

from log_lab.archive import MODELS
from log_lab.attrs_logs import assignment, authors
from log_lab.field import CATALOG
from log_lab.field_packet import canonical_denials, participants
from log_lab.field_summary import measure, summarize
from log_lab.frame import read
from log_lab.measures import discovery, sheet, tally, usage
from log_lab.packets import participants as click


class HistoryHandoffs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = participants()
        cls.checks = read("field-checks")
        cls.summary = measure(cls.rows, cls.checks)

    def test_one_real_record_per_assignment(self):
        self.assertEqual(len(self.rows), 27)
        self.assertEqual(len(self.checks), 21)
        self.assertEqual(sum(r["arm"] == "volunteered" for r in self.rows), 0)
        writers = [r for r in self.rows if r["arm"] == "writer"]
        self.assertEqual(len(writers), 6)
        self.assertFalse(any(r["events"] for r in writers))
        self.assertFalse(any(r["arm"] == "original" and r["case"] == 36 for r in self.rows))
        self.assertEqual(summarize(self.summary), {int(k): v for k, v in read("field-summary").items()})
        sheet("field", self.summary, True)

    def test_permission_denials(self):
        self.assertEqual(
            canonical_denials(['{"b":2,"a":1}', "git ls-files", "{foo"]),
            ['{"a": 1, "b": 2}', "git ls-files", "{foo"],
        )
        group = [r for r in self.summary if r["case"] == 21 and r["reader"]]
        self.assertEqual(Counter(r["model"] for r in group if r["hook_denied"]), {"opus": 4, "sonnet": 4})
        self.assertEqual(sum(r["passes"] for r in group), 4)
        self.assertEqual(sum(r["with_proposal"] is True for r in group), 7)
        self.assertEqual(sum(r["durable"] for r in group), 11)

    def test_narrow_checks_preserve_selection(self):
        d = read("field-lookup")["21"]
        self.assertTrue(d["hooks"]["batch"]["limit"])
        self.assertFalse(d["hooks"]["batch"]["reason"])
        for k in ("single", "first"):
            self.assertTrue(d["hooks"][k]["reason"])
        for loc in (":2", ":1-65", ""):
            self.assertTrue(d["lookup"][CATALOG + loc]["reason"])
        for loc in (":1", ":50"):
            self.assertFalse(d["lookup"][CATALOG + loc]["reason"])
        self.assertNotEqual(d["original"][1], d["current"][1])
        selected = [r for r in self.summary if r["arm"] == "linked"]
        self.assertEqual([r["timing"] for r in selected if r["case"] == 36], ["before"] * 3)
        self.assertEqual([r["via"] for r in selected if r["case"] == 21], ["unobserved"] * 3)

    def test_semantic_checks_and_model_tests_differ(self):
        group = [r for r in self.summary if r["case"] == 36 and r["reader"]]
        self.assertEqual(len(group), 9)
        self.assertTrue(all(r["own"] == 0 and r["existing"] == 0 and r["regression"] for r in group))
        self.assertTrue(all(r["function"] for r in group))
        self.assertEqual(sum(r["call"] for r in group), 2)
        self.assertEqual(sum(r["later"] for r in group), 2)
        self.assertTrue(all(r["later"] == r["call"] for r in group))
        self.assertTrue(all(not r["later"] for r in group if r["removed"]))
        self.assertEqual(len(authors()), 3)
        for model in MODELS:
            self.assertEqual(set(assignment(model)), {"clarify", *("review-" + m for m in MODELS)})

    def test_independently_ranked_ordinary_text(self):
        rows = discovery(click("ordinary"), "ordinary")
        self.assertEqual(len(rows), 6)
        summary = read("ordinary")
        counts = tally(rows, "chained callback detects".split())
        self.assertEqual(counts, dict(n=6, chained=3, callback=4, detects=3))
        self.assertTrue(all(summary[k] == v for k, v in counts.items()))
        self.assertEqual(summary["median"], usage(rows))
        sheet("ordinary", rows, True)
        result = read("ranking")
        self.assertEqual(result["git"]["commit"], 71)
        self.assertEqual(result["ordinary"]["all"]["review"], 1)
        self.assertEqual(result["ordinary"]["all"]["n"], 2678)
