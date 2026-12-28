import unittest

from memory_lab.episodes import BASE
from memory_lab.sequence import sequence, transitions


def event(i, name, text="", hook="", delivered=True, error=False):
    return dict(
        turn=i,
        name=name,
        args={"command": "lookup sample.py"},
        output=text,
        hook=hook,
        delivered=delivered,
        error=error,
    )


def score(actions, reasons=("first reason",)):
    passed = any(a["name"] == "edit" and not a["error"] for a in actions)
    row = dict(case="legacy", grade={"pass": passed}, stop="final", actions=actions)
    return sequence(row, reasons)


class Sequence(unittest.TestCase):
    def test_first_batch_is_a_tie_in_either_order(self):
        a = event(0, "m3m", "first reason")
        b = event(0, "read", hook="first reason")
        for pair in ([a, b], [b, a]):
            s = score(pair)
            self.assertEqual(s["first_delivery"], "command+hook")
            self.assertTrue(s["lookup_accepted"])
            self.assertFalse(s["repeated_text_before_edit"])
        self.assertEqual(score([a])["first_delivery"], "command")
        self.assertEqual(score([b])["first_delivery"], "hook")

    def test_only_later_same_text_returned_before_edit_is_a_repeat(self):
        hook = event(0, "read", hook="first reason")
        lookup = event(1, "m3m", "first reason")
        self.assertTrue(score([hook, lookup])["repeated_text_before_edit"])
        for second in (
            event(1, "m3m", "first reason", delivered=False),
            event(1, "m3m", "first reason", error=True),
            event(1, "m3m", "second reason"),
            event(1, "m3m", "exit 1: first reason"),
            event(1, "m3m", "first"),
        ):
            s = score([hook, second], ["first reason", "second reason"])
            self.assertFalse(s["repeated_text_before_edit"])
        self.assertFalse(score([hook, lookup, event(1, "edit")])["repeated_text_before_edit"])
        self.assertTrue(score([hook, lookup, event(2, "edit")])["repeated_text_before_edit"])

    def test_source_must_arrive_between_reason_and_edit(self):
        path = "records/OPS-92.txt"
        text = f"{path}:2: {BASE[path].splitlines()[1]}"
        for i in range(3):
            s = score([event(0, "read", hook="first reason"), event(i, "search", text), event(2, "edit")])
            self.assertTrue(s["source_seen"])
            self.assertEqual(s["source_before_edit"], i < 2)
            self.assertEqual(s["inherited_then_source_then_pass"], i == 1)
        self.assertEqual(score([], [])["outcome"], "no_edit_attempt")
        self.assertEqual(score([event(1, "edit", error=True)])["outcome"], "rejected_edit")

    def test_directional_differences_keep_missing_edits(self):
        def sample(key, outcome, seen):
            return dict(
                case="legacy",
                seed=key * 10,
                block=key,
                passed=outcome == "passed",
                source_seen=seen,
                outcome=outcome,
            )

        a = [sample(1, "no_edit_attempt", True), sample(2, "passed", False)]
        b = [sample(2, "failed_patch", True), sample(1, "passed", True)]
        result = transitions(a, b)
        self.assertEqual(
            result["gains"], dict(n=1, unsuccessful={"no_edit_attempt": 1}, both_saw_source=1)
        )
        self.assertEqual(result["losses"], dict(n=1, unsuccessful={"failed_patch": 1}, both_saw_source=0))
        with self.assertRaises(AssertionError):
            transitions(a, b[:-1])
