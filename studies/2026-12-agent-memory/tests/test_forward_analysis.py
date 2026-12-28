import unittest
from copy import deepcopy

from forward_lab.analysis import assignments, delivery, paired, traversal_read


def make(i, arm, ok):
    return dict(
        id=str(i) + arm,
        case=i,
        repeat=0,
        model="sol",
        arm=arm,
        kind="code",
        control=False,
        delivered=int(arm != "omit"),
        notes=int(arm != "omit"),
        requested=True,
        ok=ok,
        behavior=ok,
        frozen=ok,
        relaxed=True,
    )


class Analysis(unittest.TestCase):
    def test_counts_losses_and_exactly_shared_state(self):
        pairs = [("usual", False), ("asked", True), ("checked", False)]
        states = {
            (i, arm): dict(events=[{}] if writes else [], initial=[], after=[])
            for i in (1, 2)
            for arm, writes in pairs
        }
        rows = [make(i, "omit", i == 1) for i in (1, 2)] + [make(i, "asked", i == 2) for i in (1, 2)]
        obs = list(assignments(rows, states))
        self.assertEqual(len(obs), 6)
        asked = [r for r in obs if r["arm"] == "asked"]
        self.assertEqual(
            paired(asked), dict(total=2, shared=0, baseline=1, treated=1, wins=1, losses=1, ties=0)
        )
        self.assertEqual(paired(asked, "relaxed")["ties"], 2)
        empty = [r for r in obs if r["arm"] != "asked"]
        self.assertTrue(all(r["shared"] and r["session"] == r["baseline"] for r in empty))
        with self.assertRaises(ValueError):
            list(assignments(rows + rows, states))

    def test_delivery_cohorts(self):
        row = dict(
            **make(1, "asked", False),
            automatic=True,
            explicit=True,
            before=1,
            on_search=True,
            path="together",
        )
        cohorts = [row, dict(row, control=True), dict(row, repeat=1), dict(row, kind="static", before=0)]
        a = delivery(cohorts)["asked"]
        self.assertEqual((a["runs"], a["seen"], a["both"], a["code"], a["before"]), (2, 2, 2, 1, 1))
        self.assertEqual(a["channels"], {"together": 2})

    def test_requires_both_branches_before_edit_outside_hook(self):
        output = (
            "as sub_ctx:\n args = ctx._protected_args + ctx.args\n ctx = sub_ctx\n"
            "as sub_sub_ctx:\n args = sub_ctx.args\n sub_ctx = sub_sub_ctx"
        )
        act = dict(action="sed -n '520,600p' src/click/shell_completion.py", batch=1, result=output)
        row = dict(case=20, tools=[act, dict(batch=2)])
        self.assertEqual(traversal_read(row, 2), 1)
        for updates in [
            dict(action="m3m lookup shell_completion.py"),
            dict(batch=2),
            dict(result="", hook=output),
            dict(result=output.split("as sub_sub_ctx")[0]),
        ]:
            changed = deepcopy(row)
            changed["tools"][0].update(**updates)
            self.assertIsNone(traversal_read(changed, 2))
        self.assertIsNone(traversal_read(row, 1))
        self.assertIsNone(traversal_read(row, None))
