import unittest
from collections import Counter

from forward_lab.archive import redact
from forward_lab.assess import STRICTER, discordant, grade, grades, methods
from forward_lab.checks import result
from forward_lab.wording import ARMS, MODELS, order


class Assessment(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="masked", case=13, model="sol", repeat=0)
        self.review = dict(id="masked", primary="1", check="1", extra="", basis="Focused test")
        self.task = dict(case=13, kind="code")
        self.good = result("Visible task", True, "Tested", "task")
        self.own = [dict(exit=0, summary="1 passed")]

    def test_keeps_historical_failures(self):
        evidence = dict(
            tests=[self.good, result(STRICTER[13], False, "Callback lost", "boundary")],
            own=self.own,
        )
        g = grade(self.row, self.task, self.review, evidence)
        self.assertEqual(g["label"], "Boundary missed")
        self.assertTrue(g["requested"] and g["relaxed"])
        self.assertFalse(g["ok"] or g["compatible"] or g["frozen"])
        evidence["own"][0]["exit"] = 1
        self.assertFalse(grade(self.row, self.task, self.review, evidence)["relaxed"])

    def test_requires_both_patch_and_behavior(self):
        for manual, exit in ((dict(primary="0"), 0), (dict(check="0"), 0), ({}, 1)):
            self.own[0]["exit"] = exit
            obs = dict(tests=[self.good], own=self.own)
            g = grade(self.row, self.task, {**self.review, **manual}, obs)
            self.assertTrue(g["behavior"])
            self.assertEqual(g["label"], "Incomplete patch")
            self.assertFalse(g["ok"] or g["frozen"])

    def test_isolates_newline_prerequisite(self):
        calibration = dict(prerequisite=True, with_detection=True, preview=True)
        raw = result("Stable docstring newline behavior", False, "Original", "task")
        obs = dict(tests=[raw], own=self.own, calibration=calibration)
        t = dict(self.task, case=6)
        row = dict(self.row, case=6)
        g = grade(row, t, self.review, obs)
        self.assertFalse(g["frozen"])
        self.assertTrue(g["ok"])
        self.assertEqual(obs["tests"], [raw])
        for flag in calibration:
            v = dict(obs, calibration={**calibration, flag: False})
            self.assertFalse(grade(row, t, self.review, v)["ok"])

    def test_does_not_drop_missing_or_stray_evidence(self):
        t = dict(self.task, kind="static")
        for obs, reviews in (({}, {}), ({"other": {}}, {"masked": self.review})):
            with self.assertRaises(ValueError):
                grades([self.row], [t], reviews, obs)
        g = grade(self.row, t, dict(self.review, check="0", extra="1"), None)
        self.assertTrue(g["requested"])
        self.assertFalse(g["ok"])
        self.assertEqual(g["extra"], "1")

    def test_repeat_only_client_with_split_first_outcome(self):
        rows = [
            dict(self.row, id=str(i), model=m, repeat=k)
            for i, (m, k) in enumerate(
                [("sol", 0), ("sol", 0), ("sonnet", 0), ("sonnet", 0), ("sonnet", 1)]
            )
        ]
        grades = {r["id"]: {"ok": i in (1, 4)} for i, r in enumerate(rows)}
        self.assertEqual(discordant(rows, grades), {"sol": [13], "sonnet": []})

    def test_includes_unittest_methods_and_parameter_changes(self):
        template = """class BlackTestCase:
    @parametrize('a', [{}])
    def test_cache(self):
        pass

async def test_option():
    pass
"""
        first, second = [methods("file", template.format(i)) for i in range(2)]
        self.assertEqual(set(first), {"file::BlackTestCase::test_cache", "file::test_option"})
        self.assertNotEqual(first, second)

    def test_rotates_positions(self):
        for m in MODELS:
            blocks = list(order(m))
            self.assertEqual(len(blocks), 9)
            for key in (0, 1):
                self.assertEqual(
                    Counter((x[key], x[2]) for x in blocks),
                    Counter((k, arm) for k in range(key, key + 3) for arm in ARMS),
                )

    def test_remove_unrelated_result_path(self):
        raw = "<tmp>/m3m-saturation.abc123/lib/python/yaml/serializer.py"
        self.assertNotIn("abc123", redact(raw))
        self.assertEqual(redact("src/yaml/serializer.py"), "src/yaml/serializer.py")
