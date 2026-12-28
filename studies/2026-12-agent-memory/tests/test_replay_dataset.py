import csv
import json
import tempfile
import unittest
from pathlib import Path

from replay_lab.dataset import controls, index, relations, sheet
from replay_lab.release import embedded


class DatasetTests(unittest.TestCase):
    def test_script_context_encoded_data(self):
        text = "</script><script>unsafe()</script>"
        encoded = embedded(dict(project=text))
        self.assertNotIn("<", encoded)
        self.assertEqual(json.loads(encoded)["project"], text)

    def test_receipts_cannot_be_reused_for_an_earlier_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            for d in ("controls", "recovery", "fresh"):
                (raw / d).mkdir()
            good = dict(id="a", status="reproduced", python="3.9")
            bad = dict(good, status="no_exact_flip", base="earlier")
            (raw / "controls/p.jsonl").write_text(json.dumps(good) + "\n")
            (raw / "recheck.jsonl").write_text(json.dumps(bad) + "\n")
            (raw / "repeat.jsonl").write_text(json.dumps(dict(good, base="earlier")) + "\n")
            cuts = {"a": dict(base="earlier", state="rewound", audit={})}
            *_, stable, stats = controls(raw, {"a": {}}, cuts)
            self.assertFalse(stable)
            self.assertEqual(stats["lost_on_move"], 1)
            self.assertEqual(stats["gained_on_repeat"], 1)
            (raw / "repeat.jsonl").write_text(json.dumps(dict(good, base="published")) + "\n")
            with self.assertRaises(ValueError):
                controls(raw, {"a": {}}, cuts)

    def test_no_duplicated_labels_or_spreadsheet_formulas(self):
        self.assertEqual(index([{"id": "a"}], {"a"}), {"a": {"id": "a"}})
        with self.assertRaises(ValueError):
            index([{"id": "a"}, {"id": "a"}])
        with self.assertRaises(ValueError):
            sheet([{"id": "=A2"}])

    def test_grouped_line_provenance_and_cross_file_mentions(self):
        audit = dict(prompt_refs=[], early_refs=["a"], later_refs=["d"], cross=["d"])
        lead = dict(witnesses=[dict(previous="a")] * 2, chains=[dict(a="h", b="a")])
        output = list(csv.DictReader(sheet(list(relations("c", audit, lead))).splitlines()))
        self.assertEqual(len(output), 2)
        self.assertEqual(output[0]["lines"], "2")
        self.assertEqual(output[0]["chains_from"], "h")
        self.assertEqual(output[1]["later_only"], "1")
        self.assertEqual(output[1]["lines"], "0")
