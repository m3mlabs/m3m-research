import unittest

from log_lab.voluntary import behavior, commands, previous


class Commands(unittest.TestCase):
    def test_help_examples_and_shell_boundaries(self):
        self.assertEqual(
            list(commands('echo "m3m link x"; m3m link --help && m3m lookup src/a.py')), ["lookup"]
        )
        self.assertEqual(
            list(commands("m3m status | head\nm3m link src/x:1 --reason 'explain; m3m update'")),
            ["status", "link"],
        )

    def test_state_not_span_motion(self):
        r = dict(
            case=1,
            model="sonnet",
            arm="omit",
            tools=[],
            initial=[dict(id="one", reason="text", spans=[1])],
            after=[dict(id="one", reason="text", spans=[2])],
        )
        b = behavior(r)
        self.assertFalse(b["changed"] or b["added"])
        r["after"][0]["reason"] = "different"
        self.assertEqual(behavior(r)["changed"], ["one"])

    def test_archived_comparisons(self):
        data = previous()
        for block, n, attempts, saved in [
            ("review", 18, [0, 0], [0, 0]),
            ("invited", 36, [33, 2], [33, 2]),
            ("code", 19, [8, 0], [0, 0]),
            ("omission", 7, [4, 0], [0, 0]),
        ]:
            s = data[block]["totals"]
            for k, want in [("sessions", [n, n]), ("write", attempts), ("added", saved)]:
                self.assertEqual([s[m][k] for m in ("sol", "sonnet")], want)
        self.assertEqual(data["code"]["totals"]["sol"]["write_tasks"], 5)
        self.assertEqual(data["code"]["totals"]["sol"]["blocked"], 8)
