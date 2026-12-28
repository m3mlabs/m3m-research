import csv
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from memory_lab.arrival import export
from memory_lab.contrast import build
from memory_lab.workspace import ROOT


class Contrast(unittest.TestCase):
    def test_reproduce_arrival_from_archived_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with ZipFile(ROOT / "results/pilot.zip") as z:
                z.extractall(root)
            (root / "clauses.json").write_bytes((ROOT / "results/clauses.json").read_bytes())
            a = export(root, root / "facts", False)["initial"]
            self.assertEqual(a["empty"]["all"]["seen"], 33)
            self.assertEqual(a["actual"]["all"]["seen"], 35)
            cases = a["reference"]["searchable"]
            self.assertEqual(cases["superseded_delivery"], 8)
            self.assertEqual(cases["by_arrival"]["only_here"]["n"], 7)
            self.assertEqual(cases["by_arrival"]["earlier"]["n"], 24)
            self.assertEqual(cases["by_arrival"]["same"]["n"], 9)
            with (root / "facts/arrivals.csv").open() as f:
                self.assertEqual(len(list(csv.DictReader(f))), 256)
            output = root / "contrast.html"
            build(root, output, False)
            html = output.read_text()
            data = json.loads(html.split('type="application/json">')[1].split("</script>")[0])
            self.assertEqual(len(data["tasks"]), 8)
            self.assertEqual(len(data["conditions"]), 4)
            q = data["tasks"]["parallel"]["runs"]
            self.assertEqual(q["initial-empty"][1]["calls_to_current"], 10)
            self.assertEqual(q["initial-reference"][1]["calls_to_current"], 2)
            self.assertEqual(q["initial-reference"][1]["first_source_batch"], 2)
            self.assertFalse(q["initial-empty"][1]["patch"])
            self.assertTrue(q["initial-reference"][1]["passed"])
            self.assertNotIn("<think>", html)
