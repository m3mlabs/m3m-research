import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from memory_lab.package import INCLUDE, portable
from memory_lab.validate import EXPECTED, HISTORICAL


class Package(unittest.TestCase):
    def test_history_aggregate_must_not_embed_review_text(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "history" / "summary.json"
            path.parent.mkdir()
            path.write_text('{"review":[1,"excerpt"]}')
            with self.assertRaises(ValueError):
                portable(path)
            path.write_text('{"n":12,"review":[1,2]}')
            self.assertEqual(portable(path), path.read_bytes())

    def test_history_never_collects_traces_or_labels(self):
        self.assertFalse(set(HISTORICAL) & EXPECTED.keys())
        for k in HISTORICAL:
            self.assertLessEqual(set(INCLUDE[k].split()), {"summary.json", "comparison.json"})

    def test_refuse_locations_and_unexpected_data(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "record.json"
            for example in ["/Users/example", "Bearer example", "<think>", "/var/folders/example"]:
                path.write_text(example)
                with self.assertRaises(ValueError):
                    portable(path)
            path.write_text("handbook/retries.txt")
            self.assertEqual(portable(path), path.read_bytes())
