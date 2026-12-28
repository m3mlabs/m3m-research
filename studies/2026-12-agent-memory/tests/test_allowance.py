import unittest
from copy import deepcopy

from memory_lab.allowance import Pooled, check_pair
from memory_lab.historical import review


class Script:
    def session(self):
        return []

    def complete(self, state, messages, tools, seed, limit):
        assert limit == (3500 if not state else 1200)
        state.append(limit)
        raw = "<tool_call><function=read><parameter=path>x</parameter></function></tool_call>"
        if len(state) == 2:
            return "PASS", dict(generated=1000, prefill=40, finish="stop")
        return raw, dict(generated=2300, prefill=20, finish="stop")


class Tools:
    session_start = ""
    initial_head = "snapshot"

    def __init__(self):
        self.history = []

    def act(self, name, args):
        self.history.append(dict(name=name, args=args))
        return "A file"


class Allowance(unittest.TestCase):
    def test_multiple_roles_get_separate_totals(self):
        model = Pooled(Script())
        for _ in range(2):
            r = review(model, Tools(), "scope", 1)
            self.assertEqual((r["output_tokens"], r["answer"]), (3300, "PASS"))
            self.assertEqual(len(r["actions"]), 1)
            self.assertTrue(r["actions"][0]["delivered"])

    def test_reject_wrong_remaining_and_opening(self):
        model = Pooled(Script())
        with self.assertRaises(ValueError):
            model.complete(model.session(), [], [], 1, 500)
        row = dict(
            seed=1,
            initial_head="head",
            inline="",
            stop="final",
            answer="PASS",
            actions=[],
            turns=[dict(generated=4, prefill=5, input_hash="a")],
            output_tokens=4,
            prefill_tokens=5,
        )
        after = deepcopy(row)
        check_pair(row, after)
        after["turns"][0]["input_hash"] = "b"
        with self.assertRaises(AssertionError):
            check_pair(row, after)

    def test_shortened_turn_is_invalid_in_pooled_study(self):
        row = dict(
            seed=1,
            initial_head="head",
            inline="",
            stop="token_cap",
            answer="",
            actions=[],
            turns=[dict(generated=1400, prefill=5, input_hash="a")],
            output_tokens=1400,
            prefill_tokens=5,
        )
        with self.assertRaises(AssertionError):
            check_pair(row, deepcopy(row))
        after = deepcopy(row)
        after["turns"][0]["generated"] = after["output_tokens"] = 3500
        check_pair(row, after)
