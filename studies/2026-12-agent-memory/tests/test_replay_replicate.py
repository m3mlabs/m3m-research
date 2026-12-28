import unittest

from replay_lab.consequences import Edit
from replay_lab.replicate import confirm, scheduled


class ReplicationTests(unittest.TestCase):
    def test_same_losses_twice_with_green_new_checks(self):
        labels = {"new", "old", "extra"}

        def run(*failed):
            return {
                "exit": int(bool(failed)),
                "status": {k: "failed" if k in failed else "passed" for k in labels},
            }

        def classify(broken, baseline=None):
            return confirm({"new"}, labels, baseline or [run("new")] * 2, [run()] * 2, broken, {"old"})

        self.assertEqual(classify([run("old")] * 2), ("replicated", ["old"]))
        self.assertEqual(classify([run("extra", "old")] * 2), ("replicated", ["extra", "old"]))
        self.assertEqual(classify([run("old"), run()])[0], "unstable")
        self.assertEqual(classify([run("new", "old")] * 2)[0], "not_replicated")
        self.assertEqual(classify([run("extra")] * 2)[0], "not_replicated")
        self.assertEqual(classify([run("old")] * 2, [run()] * 2)[0], "bad_control")
        self.assertEqual(classify([run("old"), {}])[0], "unresolved")
        self.assertEqual(classify([dict(exit=0, status=run("old")["status"])] * 2)[0], "unresolved")
        with self.assertRaises(ValueError):
            classify([run("old")])

    def test_probes_require_a_unique_reconstructed_edit(self):
        edit = Edit("x.py", 9, ("pass\n",), ("f()\n",), "skip_else")
        probe = dict(
            reader="r",
            first=9,
            last=9,
            mode=edit.mode,
            path="x.py",
            state="earlier_regression",
            lost=["past"],
            tests=["past"],
        )
        candidates = [("r", edit, {"past"})]
        self.assertEqual(scheduled([probe], candidates), {"r": [(probe, edit)]})
        for bad in ([], [probe, probe], [dict(probe, first=8)], [dict(probe, lost=["other"])]):
            with self.assertRaises(ValueError):
                scheduled(bad, candidates)
