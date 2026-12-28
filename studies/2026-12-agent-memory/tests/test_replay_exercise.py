import tempfile
import unittest
from pathlib import Path

from replay_lab.consequences import Edit, branch_edits, classify, edits, eligible
from replay_lab.exercise import predecessors

PATCH = """diff --git a/src/c.py b/src/c.py
--- a/src/c.py
+++ b/src/c.py
@@ -3,3 +3,4 @@
 keep
-before
+after
+again
 end
@@ -12 +13 @@
-no
+yes
diff --git a/tests/test_c.py b/tests/test_c.py
--- a/tests/test_c.py
+++ b/tests/test_c.py
@@ -4 +4 @@
-no
+yes
"""


def receipt(before, after, touched=(4,)):
    old = dict(exit=0, status={"old": "passed"}, lines={"old": [["src/c.py", 5]]})
    return dict(
        id="later",
        base="revision",
        earlier_before=old,
        earlier_after=old,
        current_before=dict(exit=1, status={"new": before}),
        current_after=dict(
            exit=0, status={"new": after}, lines={"new": [["src/c.py", i] for i in touched]}
        ),
    )


class ExerciseTests(unittest.TestCase):
    def test_nonconsecutive_hunks_and_test_exclusion(self):
        self.assertEqual(
            edits(PATCH),
            [
                Edit("src/c.py", 4, ("before\n",), ("after\n", "again\n")),
                Edit("src/c.py", 13, ("no\n",), ("yes\n",)),
            ],
        )

    def test_reversal_checks_context_and_location(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            f = root / "a.py"
            f.write_text("keep\nchanged\n")
            edit = Edit("a.py", 2, ("restore\n",), ("changed\n",))
            edit.omit(root)
            self.assertEqual(f.read_text(), "keep\nrestore\n")
            with self.assertRaises(ValueError):
                edit.omit(root)
            with self.assertRaises(ValueError):
                Edit("../a.py", 1, (), ("x\n",)).omit(root)

    def test_only_distinct_passing_checks_for_eligible_earlier_jobs(self):
        job = dict(id="later", checkout="revision", allowed_earlier_jobs="earlier")
        tasks = {"earlier": {"FAIL_TO_PASS": ["old"]}, "later": {"FAIL_TO_PASS": ["new"], "patch": PATCH}}

        def matches(r):
            return eligible(job, tasks, r)

        self.assertEqual(matches(receipt("failed", "passed")), [(edits(PATCH)[0], {"old"})])
        self.assertEqual(matches(receipt("passed", "passed")), [])
        self.assertEqual(matches(receipt("failed", "passed", (4, 5))), [])
        changed = receipt("failed", "passed")
        changed["earlier_after"] = {"exit": 5, "status": {}}
        self.assertEqual(matches(changed), [])
        with self.assertRaises(ValueError):
            matches(dict(changed, base="other"))
        tasks["earlier"]["FAIL_TO_PASS"] = ["new"]
        self.assertEqual(matches(receipt("failed", "passed")), [])
        job["allowed_earlier_jobs"] = ""
        self.assertEqual(predecessors(job), [])
        self.assertEqual(matches(receipt("failed", "passed")), [])

    def test_only_omit_uncovered_arms(self):
        source = "if a:\n    original()\nelif b:\n    second()\nelse:\n    fallback()\n"
        after = {("f.py", i) for i in (2, 4, 6)}
        edits = list(branch_edits("f.py", source, after, {("f.py", 4)}))
        self.assertEqual(
            [(edit.mode, edit.first, edit.old) for edit, _ in edits],
            [
                ("skip_if", 1, ("if False:\n",)),
                ("skip_else", 6, ("    pass\n",)),
            ],
        )
        self.assertEqual(list(branch_edits("f.py", source, after, after)), [])

    def test_unresolved_is_neither_success_nor_regression(self):
        green = dict(exit=0, status={"now": "passed"})
        red = dict(exit=1, status={"past": "failed"})

        def result(now, previous):
            return classify(now, previous, ["now"], ["past"])[0]

        self.assertEqual(result(green, red), "earlier_regression")
        self.assertEqual(result(green, {}), "unresolved")
        self.assertEqual(result({}, red), "unresolved")
        self.assertEqual(result(green, dict(exit=0, status={"past": "expected"})), "unresolved")
        self.assertEqual(result(dict(exit=1, status={"now": "failed"}), red), "request_failed")
        self.assertEqual(result(green, dict(exit=0, status={"past": "passed"})), "no_detected_loss")
