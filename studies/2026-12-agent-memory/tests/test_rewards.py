import unittest

from memory_lab.rewards import SIGNALS, groups, reviewer


def pair(case, left, right):
    def result(arm, passed):
        return dict(
            arm=arm,
            block=1,
            seed=42,
            case=case,
            initial=arm == "actual",
            passed=passed,
            complete_pass=False,
        )

    return result("empty", left), result("actual", right)


class Reward(unittest.TestCase):
    def test_identical_pass_differences_cannot_rank_reviews(self):
        rows = [dict({k: 0 for k in SIGNALS}, case="quota", passes=i % 2) for i in range(4)]
        r = groups(rows)
        self.assertEqual(r["raw_varies_empty_handoffs"], 1)
        self.assertEqual(r["mixed"]["pass_delta"], 0)
        rows[0].update(wrote=1, pass_delta=-1)
        self.assertEqual(groups(rows)["mixed"]["pass_delta"], 1)
        self.assertEqual(groups(rows)["delta_varies_with_gain"], 0)
        rows[1].update(wrote=1, pass_delta=1)
        self.assertEqual(groups(rows)["delta_varies_with_gain"], 1)

    def test_one_review_can_have_opposite_effects(self):
        w = dict(case="legacy", block=1, seed=7, wrote=True, final=False, audit_complete=True)
        pairs = [pair("legacy", False, True), pair("upgrade", True, False)]
        result = reviewer(w, pairs)
        self.assertEqual((result["pass_delta"], result["gains"], result["losses"]), (0, 1, 1))
        self.assertEqual((result["complete"], result["complete_final"]), (1, 0))
        with self.assertRaises(AssertionError):
            reviewer(w, pairs[:1])
        with self.assertRaises(AssertionError):
            reviewer(w, [pairs[0], pairs[0]])
        pairs[-1][1]["seed"] = 777
        with self.assertRaises(AssertionError):
            reviewer(w, pairs)

    def test_empty_handoff_requires_exact_grade_replay(self):
        w = dict(case="quota", block=1, seed=7, wrote=False, final=False, audit_complete=None)
        left, right = pair("quota", False, True)
        right.update(session_copy="empty", initial=False)
        with self.assertRaises(AssertionError):
            reviewer(w, [(left, right)])
        right["passed"] = False
        self.assertEqual(reviewer(w, [(left, right)])["pass_delta"], 0)
