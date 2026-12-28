import unittest

from log_lab.frame import read
from log_lab.measures import capture, discovery, observed, pre, sheet, summarize
from log_lab.packets import participants


class AgentEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cap = capture(participants("capture"))
        cls.disc = discovery(participants("discovery"))
        cls.totals = summarize(cls.cap, cls.disc)

    def test_chronology(self):
        row = dict(tools=[{"batch": 1}, {"batch": 2}, {"batch": 2}])
        self.assertTrue(pre(row, 1, 3))
        self.assertTrue(pre(row, 0, 3))
        self.assertFalse(pre(row, 2, 3))
        self.assertFalse(pre(row, 3, 3))
        self.assertFalse(pre(row, None, 3))

    def test_never_treat_a_memory_echo_as_a_second_source(self):
        statement = "chained group completion can stop after the first command"
        tools = [
            dict(tool="Bash", action="m3m show one", result=statement),
            dict(tool="Read", action="worklog/review.txt", result=statement),
            dict(tool="Edit", action="write", result=statement),
            dict(
                tool="Bash",
                action="sed -n '1,110p' worklog/0ef55fda47bb/review.txt; m3m show x",
                result=statement,
            ),
        ]
        self.assertEqual(list(observed(dict(tools=tools))), [2, 4])

    def test_writable_and_landing(self):
        data = self.totals
        self.assertEqual([d["added"] for d in data["capture"].values()], [7, 0, 1])
        self.assertEqual(sum(d["task"] for d in data["capture"].values()), 21)
        self.assertEqual(sum(d["all_checks"] for d in data["capture"].values()), 19)
        self.assertEqual(data["transfer"]["merged"], dict(visible=0, hits=0))
        self.assertEqual(data["transfer"]["next_branch"], dict(visible=8, hits=16))
        self.assertEqual(data["notes"]["truth"], dict(supported=7, mixed=1))
        self.assertEqual(sum(len(r["ambiguous"].split()) for r in self.cap), 3)

    def test_appropriate_units(self):
        s = self.totals
        self.assertEqual(len({r["case"] for r in self.disc}), 1)
        self.assertEqual(s["variants"], dict(patch=36, source_patch=17))
        self.assertEqual([v["chained"] for v in s["discovery"].values()], [0, 0, 6, 2, 4, 6])
        self.assertEqual(s["discovery"]["logs"]["both_source"], 6)
        self.assertEqual(s["discovery"]["logs"]["raw"], 0)
        self.assertEqual(s["discovery"]["pointer"]["raw_prior"], 2)
        self.assertEqual(sum(r["detects"] for r in self.disc), 11)
        self.assertEqual(sum(r["callback"] for r in self.disc), 6)
        self.assertEqual(s["before"], 16)
        self.assertEqual(s["introduced"]["touched"], 8)
        self.assertEqual(s["introduced"]["drifted"], 10)
        self.assertEqual(s["introduced"]["search_hook"], 3)
        self.assertTrue(all(r["own"] and r["nested"] and r["suite"] and r["cleanup"] for r in self.disc))

    def test_frozen_evidence(self):
        sheet("discovery", self.disc, True)
        sheet("capture", self.cap, True)
        self.assertEqual(self.totals, read("summary"))
