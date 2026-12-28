import unittest

from replay_lab.challenges import attribute, definitions, validated
from replay_lab.isolate import prior_version


class ChallengeTests(unittest.TestCase):
    def setUp(self):
        self.probe = dict(reader="b", path="a.py", first=4, last=4, mode="skip_if", lost=["old"])
        self.jobs = {"b": {"allowed_earlier_jobs": "a"}}
        self.tasks = {
            "a": {"FAIL_TO_PASS": ["old"]},
            "b": {"FAIL_TO_PASS": ["new"], "PASS_TO_PASS": ["guard"]},
        }

    def test_count_loss_outside_and_inside_published_checks(self):
        def twice(*failed):
            result = dict(
                exit=int(bool(failed)),
                status={s: "failed" if s in failed else "passed" for s in ("old", "new", "guard")},
            )
            return [result, result]

        hit = {"b": [(self.probe, None)]}
        for n, extra in enumerate([[], ["guard"]]):
            variant = dict(
                self.probe, broken=twice("old", *extra), state="replicated", failed=extra + ["old"]
            )
            receipt = dict(id="b", before=twice("new"), fixed=twice(), variants=[variant])
            (item,) = validated(self.tasks, hit, [receipt])
            self.assertEqual(item["published_failed"], n)
            variant["failed"] = []
            with self.assertRaises(ValueError):
                validated(self.tasks, hit, [receipt])

    def test_reused_test_names_require_comparable_bodies(self):
        before = b"def test_f():\n    assert a\n"
        after = before + b"    assert b\n"
        later = b"# different line\n\n" + after
        edit = prior_version("test.py", "test_f", before, after, later)
        self.assertEqual(edit.first, 3)
        self.assertEqual("".join(edit.old), before.decode())
        self.assertIsNone(prior_version("test.py", "test_f", before, after, before))
        self.assertIsNone(prior_version("test.py", "test_f", before, after, after * 2))
        self.assertIsNone(prior_version("test.py", "test_f", before, before, before))
        self.assertIsNone(prior_version("test.py", "test_f", b"", after, later))
        self.assertEqual(definitions(after), definitions(later))
        self.assertNotIn("test_f", definitions(after * 2))

    def test_require_two_consistent_outcomes_and_the_right_predecessor(self):
        good = ["passed"] * 2
        bad = ["failed"] * 2
        evidence = dict(
            self.probe,
            earlier="a",
            test="old",
            control=good,
            after=bad,
            before=good,
            state="only_strengthened_test",
        )

        def check(*rows):
            return attribute(rows, self.jobs, self.tasks, [self.probe])

        self.assertEqual(check(evidence)[0]["state"], "only_strengthened_test")
        self.assertEqual(
            check(dict(evidence, before=bad, state="fails_either_version"))[0]["state"],
            "fails_either_version",
        )
        for change in (
            dict(control=bad),
            dict(before=bad),
            dict(after=["passed", "failed"]),
            dict(earlier="future"),
            dict(first=3),
            dict(test="new"),
        ):
            with self.assertRaises(ValueError):
                check(dict(evidence, **change))
        with self.assertRaises(ValueError):
            check(evidence, evidence)
