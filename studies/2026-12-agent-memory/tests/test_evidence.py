import unittest

from memory_lab.agent import tools_for
from memory_lab.budget import Countdown, jobs
from memory_lab.evidence import check_trace, contrast, costs
from memory_lab.probe import prompts


class DataQuality(unittest.TestCase):
    def test_mismatched_seeds_and_invalid_costs(self):
        row = dict(
            case="hosted",
            block=1,
            seed=12,
            passed=False,
            output_tokens=8,
            prefill_tokens=19,
            seconds=3,
            calls=2,
        )
        self.assertIsNone(costs([row])["per_pass"]["seconds"])
        b = dict(row, passed=True, seconds=7)
        comparison = contrast([row], [b])
        self.assertEqual(comparison["helped"], 1)
        self.assertEqual(comparison["mean_change"]["seconds"], 4)
        self.assertIsNone(comparison["both_pass_change"])
        with self.assertRaises(ValueError):
            contrast([row], [dict(b, block=2)])
        with self.assertRaises(AssertionError):
            contrast([row], [dict(b, seed=13)])

    def test_rejects_inaccurate_tool_return(self):
        action = dict(
            turn=0,
            delivered=True,
            error=False,
            name="read",
            args=dict(path="web/welcome.py"),
            output="invented",
        )
        t = dict(prompt=5, prefill=5, generated=2, finish="stop")
        row = dict(
            case="welcome",
            actions=[action],
            turns=[t, t],
            output_tokens=4,
            input_tokens=10,
            prefill_tokens=10,
        )
        with self.assertRaises(AssertionError):
            check_trace(row, {}, 100)

    def test_balanced_budget_comparison(self):
        for idx in [6, 7]:
            work = jobs(idx)
            self.assertEqual(len(work), 24)
            for choice in ("writer", "empty", "reference"):
                self.assertEqual(sum(a == choice for _, a in work), 8)
            self.assertNotIn(("onsite", "empty"), [(ep.name, arm) for ep, arm in work])

    def test_notice_counts_parallel_calls_individually(self):
        class Echo:
            def complete(self, state, messages, *args):
                return messages

        fake = Countdown(Echo())
        for role, n in [("writer", 7), ("reader", 10)]:
            messages = [dict(role="user", content="a")]
            self.assertEqual(fake.complete(None, messages, tools_for(role), 1, 4)[0]["content"], "a")
            messages.extend([dict(role="tool", content=str(i)) for i in range(2)])
            actual = fake.complete(None, messages, tools_for(role), 1, 4)
            self.assertEqual(actual[-2]["content"], "0")
            self.assertTrue(actual[-1]["content"].endswith(f"{n} tool calls remaining."))

    def test_probe_has_two_transcripts_per_distinct_reader(self):
        items = list(prompts())
        self.assertEqual(len(items), 14)
        self.assertEqual(len({str(p) for _, p in items}), 14)
