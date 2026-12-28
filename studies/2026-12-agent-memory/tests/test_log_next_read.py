import unittest

from log_lab.frame import read
from log_lab.measures import discovery
from log_lab.packets import participants


class SecondHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = read("next-read")
        cls.rows = {r["id"]: r for r in discovery(participants("discovery")) if r["arm"] == "reason"}

    def test_keep_identical_code_and_separate_transfer_from_creation(self):
        self.assertEqual(self.rows.keys(), self.records.keys())
        self.assertEqual(len(self.records), 6)
        for key, r in self.rows.items():
            self.assertTrue(r["nested"] and r["chained"])
            submitted = self.records[key]["submitted"]
            omitted = self.records[key]["omitted"]
            self.assertEqual(submitted["tree"], omitted["tree"])
            self.assertEqual(submitted["merged"]["responses"], omitted["merged"]["responses"])
            self.assertTrue(submitted["merged"]["inherited"])
            self.assertTrue(omitted["next_branch"]["inherited"])
            self.assertEqual(submitted["next_branch"]["inherited"], not r["touched"])
            self.assertEqual("unlanded" in submitted["merged"]["startup"]["codex"], r["touched"])

    def test_drift_is_visible_in_detailed_lookup(self):
        for case in self.records.values():
            for policy in case.values():
                for step in ("merged", "next_branch"):
                    state = policy[step]
                    output = state["responses"]
                    self.assertEqual(state["spans"], 2)
                    self.assertEqual(state["drifted"], 2 if state["inherited"] else 0)
                    self.assertEqual(output["codex"], output["claude-code"])
                    self.assertEqual(state["startup"]["codex"], state["startup"]["claude-code"])
                    self.assertIn("open drift", state["startup"]["codex"])
                    for response in output.values():
                        self.assertTrue(response["full"])
                        self.assertEqual(response["inherited"], state["inherited"])
                    self.assertIn("(proposed)", output["codex"]["body"])
                    self.assertNotIn("drift", output["codex"]["body"])
                    self.assertEqual("drifted" in output["lookup"]["body"], state["inherited"])
                    self.assertEqual("  diff" in output["lookup"]["body"], state["inherited"])

    def test_both_claude_models_detect_the_reversal(self):
        for r in self.rows.values():
            if r["model"] in ("opus", "sonnet"):
                self.assertTrue(r["detects"])
                self.assertEqual(r["touched"], r["model"] == "opus")
