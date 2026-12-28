import unittest

from memory_lab.arrival import hit, relative, selected, timeline
from memory_lab.episodes import BASE, REVISED


def event(turn, name, output="", hook="", args=None):
    return dict(
        turn=turn, name=name, args=args or {}, output=output, hook=hook, delivered=True, error=False
    )


def row(actions, case="legacy", inline=""):
    return dict(
        case=case,
        actions=actions,
        index=1,
        seed=77,
        inline=inline,
        stop="final",
        grade={"pass": True},
        turns=[dict(generated=100), dict(generated=300), dict(generated=70)],
    )


class Arrival(unittest.TestCase):
    def test_checked_origin_and_supersession(self):
        path = "records/OPS-92.txt"
        old = BASE[path].splitlines()[1]
        current = REVISED.splitlines()[1]
        self.assertIsNone(hit("upgrade", event(0, "search", f"{path}:2: {old}")))
        self.assertIsNone(hit("upgrade", event(0, "read", f"2 {current}", args=dict(path="wrong"))))
        self.assertIsNone(hit("upgrade", event(0, "m3m", f"{path}:2: {current}")))
        acts = [
            event(0, "read", hook="legacy rule"),
            event(1, "search", f"{path}:2: {current}"),
            event(2, "edit"),
        ]
        r = timeline(row(acts, "upgrade"), ["legacy rule"])
        self.assertTrue(r["superseded_delivery"])
        self.assertEqual((r["first_current_channel"], r["first_current_batch"]), ("search", 2))
        self.assertTrue(r["later_source"])
        self.assertTrue(r["available_before_edit"])
        self.assertEqual((r["calls_to_current"], r["generated_to_current"]), (2, 400))

    def test_same_batch_does_not_precede_edit(self):
        acts = [event(0, "read", hook="current reason"), event(0, "edit")]
        r = timeline(row(acts), ["current reason"])
        self.assertEqual(r["first_current_batch"], 1)
        self.assertFalse(r["available_before_edit"])
        self.assertFalse(r["available_before_attempt"])
        self.assertEqual(r["calls_to_current"], 2)
        acts[0]["delivered"] = False
        self.assertIsNone(timeline(row(acts), ["current reason"])["first_current_batch"])
        self.assertEqual(timeline(row(acts, inline="present"), [])["first_current_batch"], 0)

    def test_inline_private_and_no_delivery(self):
        self.assertEqual(relative(None, 0), "only_here")
        self.assertEqual(relative(0, None), "only_empty")
        self.assertEqual(relative(2, 1), "earlier")
        self.assertEqual(relative(4, 4), "same")
        self.assertEqual(relative(None, None), "neither")
        self.assertEqual(timeline(row([], "quota"), [])["first_current_channel"], "unseen")

    def test_selected_reason_not_the_entire_bundle(self):
        from memory_lab.audit import extract

        ms = [dict(spans=["z"], reason="z rule"), dict(spans=["a"], reason="a rule")]
        key, _ = extract("legacy", ms)
        self.assertEqual(selected("upgrade", ms, {key: [1]}), ["a rule"])
        with self.assertRaises(ValueError):
            selected("upgrade", ms, {key: [0]})
