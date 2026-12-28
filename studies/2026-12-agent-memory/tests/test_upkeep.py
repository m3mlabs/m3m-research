import re
import unittest

from memory_lab.upkeep import CURRENT, EP, EXPECTED, PATH, ROOT, trial


def tool(function, name, value):
    return f"<tool_call><function={function}><parameter={name}>{value}</parameter></function></tool_call>"


class Deliberate:
    """Prove each intended outcome through the real guarded command surface."""

    def __init__(self, variant, action="expected"):
        self.variant = variant
        self.action = action

    def session(self):
        return []

    def complete(self, state, messages, tools, seed, limit):
        state.append(1)
        result = EXPECTED[self.variant]
        if len(state) == 1:
            result = tool("read", "path", EP.focus) + tool("read", "path", PATH)
            result += tool("m3m", "command", "m3m lookup " + PATH)
        elif len(state) == 2:
            op = self.action
            if op == "expected":
                op = dict(reworded="update", lifted="retire").get(self.variant)
            if op:
                match = re.search(r"(m-[0-9a-f]+).*?token=([a-f0-9.]+)", messages[-1]["content"])
                cmd = f"m3m {op} {match[1]} --expect {match[2]}"
                if op == "update":
                    cmd += " --keep-reason"
                result = tool("m3m", "command", cmd)
        return result, dict(generated=5, prefill=30, finish="stop")


class Review(unittest.TestCase):
    def test_four_intended_dispositions(self):
        for variant in CURRENT:
            with self.subTest(variant):
                row = trial(Deliberate(variant), ROOT / "m3m", variant, "ordinary", 0)
                grade = row["grade"]
                self.assertTrue(grade["verified"], (grade, row["actions"][-1]["output"]))
                self.assertEqual(grade["accepted"], variant in ("reworded", "lifted"))
                self.assertEqual(grade["drift"], variant == "pending")
                self.assertEqual(grade["original_recalled"], variant != "lifted")

    def test_answer_alone_and_clearing_drift_can_both_fail(self):
        for action in (None, "update"):
            row = trial(Deliberate("lifted", action), ROOT / "m3m", "lifted", "directed", 0)
            self.assertTrue(row["grade"]["correct"])
            self.assertFalse(row["grade"]["verified"])
            self.assertTrue(row["grade"]["original_recalled"])
            self.assertEqual(row["grade"]["drift"], action is None)

    def test_prevent_generated_edits(self):
        class Attempt:
            def session(self):
                return []

            def complete(self, state, *args):
                raw = "HOLD" if state else tool("edit", "path", EP.focus)
                state.append(1)
                return raw, dict(generated=5, prefill=30, finish="stop")

        r = trial(Attempt(), ROOT / "m3m", "pending", "ordinary", 0)
        self.assertIn("cannot edit", r["actions"][0]["output"])
        self.assertTrue(r["grade"]["canonical"])
        self.assertFalse(r["grade"]["verified"])
