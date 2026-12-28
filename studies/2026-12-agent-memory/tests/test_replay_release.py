"""Checks that do not need any private cache, runnable against the checked-in receipts."""

import csv
import hashlib
import json
import unittest
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "results"


class ReleaseTests(unittest.TestCase):
    def test_public_outputs_match_manifest_and_page(self):
        summary = json.loads((OUT / "replay.json").read_bytes())
        checks = json.loads((OUT / "replay-checksums.json").read_bytes())
        for name, sha in checks["outputs"].items():
            self.assertEqual(hashlib.sha256((OUT / name).read_bytes()).hexdigest(), sha)
        html = (OUT / "replay.html").read_text()
        embedded = json.loads(html.split('id="data">')[1].split("</script>")[0])
        self.assertEqual(embedded["summary"], summary)
        self.assertEqual(len(embedded["records"]) - 1, summary["dated"])
        self.assertEqual(summary["queue"]["tasks"], 1000)
        self.assertEqual(summary["opening_search"]["all"]["5"]["bm25"], 104)
        self.assertEqual(summary["controls"]["twice"], 167)
        self.assertEqual(summary["writer_coverage"]["all"]["linked"], 78)
        self.assertEqual(summary["writer_coverage"]["controlled"]["chained"], 4)
        self.assertEqual(summary["writer_coverage"]["controlled"]["short_archives"], 9)
        self.assertNotIn("/Users/", html)
        self.assertNotIn("test_patch", html)

    def test_receipts_do_not_link_future_writers(self):
        with (OUT / "replay.csv").open() as f:
            table = {r["id"]: r for r in csv.DictReader(f)}
        events = [json.loads(line) for line in (OUT / "replay-stream.jsonl").read_text().splitlines()]
        slots = {e["slot"]: e for e in events}
        self.assertEqual(len(events), len(slots))
        self.assertEqual(len(slots), 2000)
        for r in events:
            row = table[r["id"]]
            self.assertEqual(r["slot"], row[r["role"] + "_slot"])
            self.assertEqual(row["in_queue"], "1")
            if r["role"] == "reader":
                self.assertEqual(row["document_hash"], r["documents"])
                self.assertEqual(r["commit"], row["opening_base"])
                self.assertEqual(len(r["prior"]), int(row["eligible_writers"]))
            for k in r["prior"]:
                prior = slots[k]
                self.assertEqual(prior["role"], "writer")
                self.assertEqual(prior["tree"], "checked")
                self.assertEqual(prior["project"], r["project"])
                self.assertNotEqual(r["id"], prior["id"])
                if r["role"] == "reader":
                    self.assertLess(prior["at"], r["at"])
                else:
                    self.assertLessEqual(prior["at"], r["at"])
        with (OUT / "replay-relations.csv").open() as f:
            for row in csv.DictReader(f):
                now = table[row["reader"]]
                prior = table[row["earlier"]]
                self.assertEqual(now["project"], prior["project"])
                self.assertLess(prior["integrated"], now["opened"])
                self.assertTrue(now["opening_base"])
