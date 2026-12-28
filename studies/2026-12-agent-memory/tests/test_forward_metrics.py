import unittest

from forward_lab.metrics import contrasts, first_source, returns_for


def tool(action, result="", hook="", batch=None, name="Bash"):
    return dict(
        tool=name, batch=batch, action=action, result=result, hook=hook, error=None, truncated=False
    )


NOTE = dict(
    id="x",
    reason="The constraint comes from a different file. Check the old assumption when changing this.",
)
PATH = "src/app.py"


class TestDelivery(unittest.TestCase):
    def test_search_can_trigger_recall_even_when_search_output_is_empty(self):
        r = dict(
            opening=[],
            tools=[
                tool("rg missing", hook=NOTE["reason"], batch=1),
                tool("m3m lookup src", result=NOTE["reason"], batch=1),
                tool("*** Update File: " + PATH, name="apply_patch", batch=2),
            ],
        )
        edit = first_source(r, [PATH])
        self.assertEqual(edit, 3)
        seen = returns_for(r, NOTE, edit)
        self.assertEqual(seen["hook"], [1])
        self.assertEqual(seen["explicit"], [2])
        self.assertEqual((seen["via"], seen["on_search"], seen["timing"]), ("together", True, "before"))

    def test_ordinary_result_is_not_an_explicit_return(self):
        r = dict(
            opening=[],
            tools=[tool("git show HEAD", result=NOTE["reason"]), tool("rg x", hook=NOTE["reason"][:72])],
        )
        seen = returns_for(r, NOTE)
        self.assertEqual(seen["fragments"], [2])
        self.assertEqual((seen["first"], seen["timing"]), (None, "unobserved"))

    def test_edit_in_same_batch_is_ambiguous(self):
        r = dict(
            opening=[],
            tools=[tool("m3m status", result=NOTE["reason"], batch=2), tool(PATH, name="Edit", batch=2)],
        )
        seen = returns_for(r, NOTE, 2)
        self.assertEqual((seen["timing"], seen["via"]), ("same batch", "explicit only"))
        self.assertFalse(seen["on_search"])
        self.assertEqual(returns_for(dict(r, opening=[NOTE["reason"]]), NOTE, 2)["first"], 0)


class TestPairing(unittest.TestCase):
    def test_discordance_keeps_losses_and_abstentions(self):
        rows = [
            dict(case=i, model="sol", arm=arm, statements=n)
            for i, values in enumerate(((0, 0), (1, 2), (0, 1), (2, 0), (0, 1)))
            for arm, n in zip(("usual", "asked"), values, strict=True)
        ]
        self.assertEqual(
            contrasts(rows),
            dict(cases=5, usual=2, asked=3, both=1, neither=1, usual_only=1, asked_only=2),
        )
        for bad in [rows[:-1], rows + rows[:1], [dict(rows[0], model="sonnet"), *rows[1:]]]:
            with self.assertRaises(ValueError):
                contrasts(bad)
