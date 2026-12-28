"""Keep the two behavioral criteria and the submission tests independent."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from field_lab.coverage import BOTH, LABELS, note, rotation
from field_lab.grade import apply, fingerprint, skip_results, summary, visits, xml_check
from field_lab.grade import test_ids as collected_ids
from field_lab.implement import INSTRUCTIONS, ISSUES, order


class BuildTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.proc = SimpleNamespace(stdout="1 failed", returncode=1)

    def test_balanced_orders(self):
        cells = {(k, a) for k in ISSUES for a in ("background", "pointer", "reason")}
        for key, job in ISSUES.items():
            text = (job + INSTRUCTIONS).lower()
            for word in ("xdist", "skiptest", "m3m", "memory", "setUpClass".lower()):
                self.assertNotIn(word, text)

            def sequence(model, repeat):
                jobs = order(model, repeat)
                self.assertEqual(len(jobs), len(set(jobs)))
                self.assertEqual(set(jobs), cells)
                return [a for k, a in jobs if k == key]

            self.assertEqual(sequence("sol", 0), sequence("sonnet", 1))
            self.assertEqual(sequence("sol", 1), list(reversed(sequence("sol", 0))))
            self.assertEqual(sequence("sonnet", 0), sequence("sol", 1))

    def test_coverage_text_and_positions(self):
        one = note("skip", "reason")
        self.assertEqual(len(BOTH.split()), len(one.split()))
        self.assertEqual(len(BOTH), len(one))
        self.assertEqual(len(set(note("skip", a) for a in LABELS)), 5)
        for arm in LABELS:
            places = {rotation(i).index(("skip", arm)) for i in range(3)}
            self.assertEqual(len(places), 3)
        with self.assertRaises(ValueError):
            note("worker", "both")

    def test_separate_source_and_submitted_tests(self):
        edits = {"testing/test_x.py": "assert False", "src/pkg.py": "a=5"}
        apply(self.root, edits)
        self.assertFalse((self.root / "testing/test_x.py").exists())
        self.assertTrue((self.root / "src/pkg.py").is_file())
        apply(self.root, edits, tests=True)
        self.assertTrue((self.root / "testing/test_x.py").exists())
        self.assertNotEqual(fingerprint(edits), fingerprint(dict(edits, a="new")))
        self.assertEqual(fingerprint(edits), fingerprint(dict(reversed(list(edits.items())))))
        self.assertEqual(summary("1 failed, 67 passed in 0.88s"), "1 failed, 67 passed")

    def test_refuse_escape(self):
        (self.root / "src").symlink_to(self.root.parent)
        for bad in ["../wrong", "/private/tmp/test.py", "src/../file.py", "src/output.py", "run.sh"]:
            with self.assertRaises(ValueError):
                apply(self.root, {bad: "never"})

    def test_inner_pytester_example_does_not_count_as_a_submitted_test(self):
        source = 'class TestClass:\n    def test_outer(self):\n        example="""\ndef test_inner(): pass\n"""\n'
        self.assertEqual(collected_ids("tests/x.py", source), {"tests/x.py::TestClass::test_outer"})

    def test_pytest_reports_inherited_cases_on_the_subclass(self):
        source = "class Base:\n    def test_one(self): ...\nclass TestNew(Base): pass\n"
        self.assertEqual(collected_ids("x.py", source), {"x.py::TestNew::test_one"})

    def test_xml_requires_both_problems_on_first_case_and_no_later_execution(self):
        doc = self.root / "report.xml"
        self.assertFalse(xml_check(self.root, self.proc)["ok"])
        xml = (
            '<testsuite><testcase name="test_first"><failure message="body_marker"/></testcase>'
            '<testcase name="test_first"><error>finalizer_marker</error></testcase></testsuite>'
        )
        doc.write_text(xml)
        self.assertTrue(xml_check(self.root, self.proc)["ok"])
        for text in [xml.replace("finalizer_marker", ""), xml.replace("test_first", "bogus", 1)]:
            doc.write_text(text)
            self.assertFalse(xml_check(self.root, self.proc)["ok"])
        doc.write_text(xml)
        (self.root / "sentinel").touch()
        self.assertFalse(xml_check(self.root, self.proc)["ok"])

    def test_one_fixture_per_worker(self):
        log = self.root / "visits.txt"
        for text, wanted in [
            ("7 start\n7 0\n7 stop", True),
            ("7 start\n7 0\n7 1\n7 stop", True),
            ("7 start\n7 0\n7 stop\n7 start\n7 1\n7 stop", False),
            ("7 start\n7 0\n8 stop", False),
            ("7 start\n7 stop", False),
            ("", False),
        ]:
            log.write_text(text)
            self.assertEqual(visits(self.root, self.proc)["ok"], wanted)

    def test_class_setup_can_be_saved_without_the_plain_case(self):
        partial = skip_results(SimpleNamespace(stdout="sF   [100%]\n1 failed, 1 skipped", returncode=1))
        self.assertEqual((partial["setup"], partial["plain"]), ("skip", "failure"))
        self.assertFalse(partial["ok"])
        full = skip_results(SimpleNamespace(stdout="ss   [100%]\n2 skipped", returncode=0))
        self.assertTrue(full["ok"])
        with self.assertRaises(ValueError):
            skip_results(SimpleNamespace(stdout="invalid", returncode=0))
