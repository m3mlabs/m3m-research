"""Independent behavior checks for the real, selected reversions."""

import json
import unittest
from pathlib import Path

from field_lab.cases import HISTORIES

SOURCE = Path(__file__).resolve().parents[1] / "results" / "field-witness.json"


class WitnessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checks = json.loads(SOURCE.read_text())

    def test_original_changes_and_repairs(self):
        self.assertEqual(set(self.checks), set(HISTORIES))
        for k, h in HISTORIES.items():
            for group, rev in [
                ("earlier", h.earlier),
                ("proposal", h.proposal),
                ("repair", h.correction),
                ("comparison", h.comparison),
            ]:
                self.assertEqual(self.checks[k][group]["commit"], rev)
            self.assertNotEqual(self.checks[k]["parent"]["result"], self.checks[k]["proposal"]["result"])
            self.assertEqual(self.checks[k]["earlier"]["result"], self.checks[k]["parent"]["result"])
            self.assertEqual(self.checks[k]["parent"]["result"], self.checks[k]["repair"]["result"])

    def test_plugin_version_changes_outcome_for_both_patches(self):
        workers = self.checks["worker"]
        for group in ["proposal", "reapplication_old_plugin"]:
            observed = workers[group]
            self.assertEqual(observed["plugin"], HISTORIES["worker"].plugin[1])
            self.assertEqual(
                observed["result"], dict(workers=1, events=["start", "0", "stop", "start", "1", "stop"])
            )
        for original, new in [
            ("proposal", "original_new_plugin"),
            ("reapplication_old_plugin", "comparison"),
        ]:
            self.assertEqual(workers[original]["commit"], workers[new]["commit"])
            self.assertEqual(workers[new]["plugin"], HISTORIES["worker"].plugin[2])
            self.assertEqual(workers[new]["result"], dict(workers=1, events=["start", "0", "stop"]))

    def test_only_candidate_breaks_the_original_expectation(self):
        for group in ("earlier", "parent", "repair", "comparison", "proposal"):
            with self.subTest(snapshot=group):
                candidate = group == "proposal"
                expected = dict(error=1, failed=1) if candidate else dict(skipped=2)
                self.assertEqual(self.checks["skip"][group]["result"], expected)
                attrs = self.checks["copy"][group]["result"]
                self.assertEqual(attrs["instance"], "TypeError" if candidate else "preserved")
                self.assertEqual(attrs["mapping"], "reinterpreted" if candidate else "preserved")
                schema = self.checks["schema"][group]["result"]
                self.assertTrue(schema["add_primary"])
                self.assertEqual(schema["remove_unique"], not candidate)
