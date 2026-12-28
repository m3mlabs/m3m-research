import tempfile
import unittest
from pathlib import Path

from forward_lab.archive import packet, reduced
from forward_lab.runtime import configure, overlay


class PublicEvidence(unittest.TestCase):
    def test_sanitize_tool_labels_but_never_silently_alter_memories(self):
        r = dict(
            seconds=42,
            api_estimate_usd=7,
            tools=[
                "m3m-case-rand33",
                "/private/tmp/forecast-study.random/x",
                "toolu_fake",
                "user@example.net",
            ],
        )
        clean = reduced(r)
        self.assertEqual(clean, dict(tools=["<trial>", "<study>/x", "<call>", "<email>"]))
        with self.assertRaises(ValueError):
            reduced(dict(r, after=[dict(reason="from user@example.net")]))

    def test_masked_grading_excludes_origins_earlier_answer_and_abstentions(self):
        note = dict(id="example", reason="constraint", spans=[dict(path="abc")])
        row = dict(case=1, arm="usual", initial=[], after=[note], answer="private")
        packet_rows = packet([row, dict(row, arm="checked"), dict(row, case=2, after=[])])
        self.assertEqual(len(packet_rows), 1)
        self.assertEqual(set(packet_rows[0]), {"id", "case", "reason", "spans"})
        self.assertNotEqual(packet_rows[0]["id"], note["id"])


class Sandbox(unittest.TestCase):
    def test_skip_user_tests_in_independent_check(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / "src").mkdir()
            configure(root, "black")
            with self.assertRaises(ValueError):
                configure(root, "black")
            changes = {
                "src/app.py": "hello",
                "tests/test_regression.py": "bad",
                "pyproject.toml": "overwrite",
            }
            overlay(root, changes)
            self.assertTrue((root / "src/app.py").exists())
            self.assertFalse((root / "tests/test_regression.py").exists())
            overlay(root, changes, tests=True)
            self.assertTrue((root / "tests/test_regression.py").exists())
            self.assertFalse((root / "pyproject.toml").exists())
            with self.assertRaises(ValueError):
                overlay(root, {"src/../escape.py": "bad"})
