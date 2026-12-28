import unittest

from replay_lab.controls import in_panel, judge, paths, resolve_selectors


def observations(code=0, **tests):
    return dict(exit=code, outcomes=tests)


class ControlTests(unittest.TestCase):
    def test_fail_pass_and_unchanged_checks(self):
        gold = dict(FAIL_TO_PASS=["a"], PASS_TO_PASS=["b"])
        pre = observations(1, a="failed", b="passed", c="passed")
        good = observations(a="passed", b="passed", c="passed")
        self.assertEqual(judge(gold, pre, good)["status"], "reproduced")
        self.assertEqual(judge(gold, good, good)["status"], "no_exact_flip")
        self.assertEqual(judge(gold, dict(error="collection"), good)["status"], "runtime")
        self.assertEqual(judge(gold, pre, observations(a="passed"))["status"], "missing_selector")
        self.assertEqual(
            judge(gold, pre, observations(a="passed", b="skipped", c="passed"))["status"],
            "regression_or_other_failure",
        )
        self.assertEqual(judge(gold, pre, observations(a="passed", b="passed"))["lost"], 1)
        self.assertEqual(judge(gold, pre, dict(good, exit=1))["status"], "regression_or_other_failure")
        self.assertEqual(judge(dict(gold, FAIL_TO_PASS=["b"]), pre, good)["status"], "invalid_labels")

    def test_short_name_alignment_must_be_unique_and_stable(self):
        label = "tests/test_show.py::test_case[hello"
        exact = label + " world]"
        value = observations(**{exact: "passed", "p.py::test_x": "failed"})
        gold = dict(FAIL_TO_PASS=[label], PASS_TO_PASS=["test_x"])
        self.assertEqual(resolve_selectors(gold, value, value), {label: exact, "test_x": "p.py::test_x"})
        for alternatives in ({label + " two]": "passed"}, {"q.py::test_x": "passed"}):
            other = observations(**{**value["outcomes"], **alternatives})
            self.assertEqual(resolve_selectors(gold, value, other), {})
            self.assertEqual(resolve_selectors(gold, other, other), {})
        self.assertEqual(resolve_selectors(dict(gold, PASS_TO_PASS=[exact]), value, value), {})
        self.assertEqual(resolve_selectors(gold, value, dict(error="failed")), {})

    def test_paths_are_data(self):
        gold = dict(FAIL_TO_PASS=["tests/test_x.py::test_a"], PASS_TO_PASS=["tests/test_x.py::test_b"])
        self.assertEqual(paths(gold), ["tests/test_x.py"])
        for value in (
            "test_a",
            "x/../../a.py::test_x",
            "--path.py::test_x",
            "x.sh::test",
            "/tmp/path.py::test",
        ):
            self.assertFalse(paths(dict(gold, PASS_TO_PASS=[value])))

    def test_historical_window(self):
        entry = dict(status="verified", landed=1609459200, paths=["file.py"], test_paths=["tests.py"])
        self.assertTrue(in_panel("sympy/sympy", entry))
        self.assertFalse(in_panel("sympy/sympy", dict(entry, landed=entry["landed"] - 1)))
        self.assertFalse(in_panel("pallets/flask", dict(entry, status="off_first_parent")))
        self.assertFalse(in_panel("unlisted/repo", entry))
