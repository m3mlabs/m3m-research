"""Check the standalone report against the two frozen archives."""

import csv
import json
import unittest
from zipfile import ZipFile

from memory_lab.evidence import DEPLOYMENT, OTHER
from memory_lab.run import SEEDS, filename
from memory_lab.workspace import ROOT


class Overview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = (ROOT / "results/overview.html").read_text()
        tag = '<script id="observations" type="application/json">'
        cls.report = json.loads(page.split(tag)[1].split("</script>")[0])

    def test_fact_arrivals_passes_and_replies(self):
        with ZipFile(ROOT / "results/controls.zip") as archive:
            rows = list(csv.DictReader(archive.read("facts/arrivals.csv").decode().splitlines()))
        arms = ["initial-empty", "initial-actual", "guided-actual", "initial-reference", "initial-inline"]
        groups = {"maintenance": OTHER, "searchable": OTHER[1:], "all": DEPLOYMENT + OTHER}
        for name, cases in groups.items():
            counts = []
            for arm in arms:
                selected = [r for r in rows if r["case"] in cases and r["design"] + "-" + r["arm"] == arm]
                self.assertEqual(len(selected), len(cases) * len(SEEDS))
                passed = [r for r in selected if r["passed"] == "True"]
                seen = sum(bool(r["first_current_batch"]) for r in selected)
                counts.append([seen, len(passed), sum(r["final"] == "True" for r in passed)])
            self.assertEqual(self.report[name], counts)

    def test_review_and_reader_token_totals_include_failures(self):
        totals = []
        for folder, arm in [("pilot", "empty"), ("pilot", "actual"), ("guidance", "actual")]:
            archive = "controls" if folder == "guidance" else "pilot"
            reviews, readers = [], []
            with ZipFile(ROOT / f"results/{archive}.zip") as data:
                for case in OTHER:
                    original = "legacy" if case == "upgrade" else case
                    for i in range(len(SEEDS)):
                        reviews.append(
                            json.loads(data.read(folder + "/" + filename(original, "writer", i)))
                        )
                        readers.append(json.loads(data.read(folder + "/" + filename(case, arm, i))))
            totals.append(
                [
                    sum(r[k] for r in rows)
                    for rows in (reviews, readers)
                    for k in ("prefill_tokens", "output_tokens")
                ]
            )
        self.assertEqual(self.report["tokens"], totals)
