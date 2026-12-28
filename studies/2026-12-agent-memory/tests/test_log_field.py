import unittest

from field_lab.history import digest
from log_lab.archive import MODELS
from log_lab.field import CATALOG, TASKS, discussion, prompt
from log_lab.field_checks import selection
from log_lab.field_run import schedule
from log_lab.frame import read


class PublicCases(unittest.TestCase):
    def test_consistent_reuse_and_earlier_assignment(self):
        indexes = {int(k): v for k, v in read("field-index").items()}
        self.assertEqual(list(indexes), [21, 36])
        for model in MODELS:
            jobs = list(schedule(model, indexes, {21: False, 36: True}))
            self.assertEqual(set(jobs[:2]), {(i, "writer") for i in TASKS})
            self.assertEqual(len(jobs), 10)
            self.assertEqual(len(set(jobs)), 10)
            self.assertIn((21, "original"), jobs)
            self.assertNotIn((36, "original"), jobs)
            self.assertIn((36, "volunteered"), jobs)
            self.assertNotIn((21, "volunteered"), jobs)
            self.assertEqual(sum(j[1] == "ranked" for j in jobs), 2)

    def test_search_unchanged_and_reason_absent_from_prompt(self):
        for case, task in TASKS.items():
            idx = read("field-index")[str(case)]
            files = {e["path"]: e["path"] for e in idx["ranking"]}
            row = read("frame")["rows"][case - 1]

            def msg(arm):
                return prompt(case, row, files, idx, arm)

            self.assertEqual(msg("linked"), msg("volunteered"))
            self.assertEqual(msg("linked"), msg("archive"))
            self.assertIn("worklog/", msg("archive"))
            self.assertTrue(msg("original").endswith(idx["original"]))
            self.assertTrue(msg("ranked").endswith(idx["ranking"][0]["path"]))
            self.assertNotIn("m3m", msg("writer").lower())
            self.assertNotIn(task["request"], msg("writer"))
            self.assertNotIn(task["reason"], msg("linked"))

    def test_dated_only(self):
        r = dict(case=5, title="A change")
        body = "<!-- instruction -->\nA detail."
        d = dict(
            created="2024-01-01",
            edited=None,
            kind="review",
            path="a",
            body=body,
            sha256=digest(body.encode()),
            status="in",
            source="primary",
        )
        docs = [d, dict(d, source="linked", body="linked"), dict(d, status="late", body="late")]
        t = dict(case=5, cutoff="2024-01-02", documents=docs)
        self.assertEqual(discussion(r, t), "A change\n\n2024-01-01 review a\nA detail.\n")
        d["edited"] = "2024-02-01"
        with self.assertRaises(ValueError):
            discussion(r, t)

    def test_hook_scope(self):
        names = [CATALOG, "ordinary.rst", "test.py"]
        self.assertEqual(selection(names, {"files": r"\.rst$"}, [r"^doc/"]), ["ordinary.rst"])
        self.assertEqual(selection(names, {}, [r"^doc/", r"\.py$"]), ["ordinary.rst"])

    def test_public_mutation_controls(self):
        data = read("field-controls")
        after = data["21"]["commit"]
        self.assertTrue(after["typo_py"] and after["typo_rst"])
        self.assertEqual(len(data["21"]["parent"]["refresh"]["findings"]), 26)
        self.assertEqual(after["refresh"]["exit"], 0)
        before = data["36"]["parent"]
        self.assertEqual(before["existing"]["exit"], 0)
        self.assertEqual(len(before["later"]["failures"]), 2)
        self.assertEqual(data["36"]["commit"]["later"]["exit"], 0)
        for k in ["parent", "commit"]:
            self.assertFalse(data["36"][k]["probe"]["wrapped_input"])
