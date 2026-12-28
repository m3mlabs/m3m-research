import unittest
from collections import Counter

from forward_lab.analysis import decoded
from forward_lab.archive import OUT
from forward_lab.branch import at_attempt, cases, checked_args


class BranchDiagnostic(unittest.TestCase):
    def test_exact_limited_arguments(self):
        self.assertEqual(
            checked_args('m3m link src/a.py:1 --reason "word; word"'),
            ["link", "src/a.py:1", "--reason", "word; word"],
        )
        valid = "m3m update m-123abc --expect 12345678.9abcdef0 --keep-reason"
        self.assertEqual(checked_args(valid), valid.split()[1:])
        for invalid in [
            'm3m link src/a.py:1 --reason "word" && echo anything',
            'm3m link src/../a.py:1 --reason "word"',
            'm3m link src/a.py:1 --reason "$(echo word)"',
            'm3m sync src/a.py:1 --reason "word"',
            'm3m link src/a.py:1 --at HEAD --reason "word"',
            'm3m link src/a.py:1 --reason "word" --json',
            "m3m update m-123abc --expect invalid --keep-reason",
        ]:
            with self.subTest(call=invalid), self.assertRaises(ValueError):
                checked_args(invalid)

    def test_reconstructs_only_comment_edits(self):
        files = {"src/a.py": "# changed\nrun()\n"}
        tail = [
            dict(
                tool="apply_patch",
                action="*** Begin Patch\n*** Update File: src/a.py\n@@\n-# was\n+# changed\n*** End Patch",
            )
        ]
        self.assertEqual(at_attempt(files, tail)["src/a.py"], "# was\nrun()\n")
        self.assertEqual(files["src/a.py"], "# changed\nrun()\n")
        tail[0]["action"] = tail[0]["action"].replace("-# was", "-code()")
        with self.assertRaises(ValueError):
            at_attempt(files, tail)

    def test_all_rejected_calls_included(self):
        actual = decoded(OUT, "branch")
        found = list(cases())
        self.assertEqual(set(actual), {r["id"] for _, r, _, _ in found})
        self.assertEqual(Counter(block for block, _, _, _ in found), dict(main=9, extended=3, wording=7))
        self.assertEqual(Counter(v["kind"] for v in actual.values()), dict(link=14, update=5))
        for block, row, n, args in found:
            replay = actual[row["id"]]
            self.assertEqual((replay["stage"], replay["position"], replay["kind"]), (block, n, args[0]))
            self.assertTrue(replay["main_refused"] and replay["branch_accepted"])
            self.assertTrue(
                all(s["resolution"] == "resolved" and not s["drifted"] for s in replay["linked"])
            )
            if "--reason" in args:
                self.assertEqual(args[-1], replay["final"]["reason"])
        raised = [k for k, r in actual.items() if any(s["drifted"] for s in r["final"]["spans"])]
        self.assertEqual(raised, ["91013df1abb5"])
