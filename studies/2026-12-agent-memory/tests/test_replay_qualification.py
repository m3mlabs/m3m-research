import json
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from replay_lab.dataset import sheet
from replay_lab.qualification import (
    candidates,
    declarations,
    extract,
    read_archive,
    review_leads,
    review_sample,
    unique_path,
)

OUT = Path(__file__).resolve().parents[1] / "results"


class QualificationTests(unittest.TestCase):
    def test_only_hunks_relevant_side_and_candidate_names(self):
        diff = """+++ newfile.py
@@ -1 +1 @@ def write_batch(x):
-    emit_result(x)
+    save_record(x)
+    # emit_result(x)
+    def __repr__(self): pass
+    def fail(): pass"""
        before = extract(diff, "-")
        after = extract(diff, "+")
        self.assertEqual(before, ({"write_batch"}, {"emit_result"}))
        self.assertEqual(after, ({"write_batch"}, {"save_record"}))
        self.assertFalse(declarations("use function preg_replace;"))
        self.assertEqual(declarations("const save_record = (row) => {}"), {"save_record"})
        caller = {"a.py": after}
        callee = {"b.py": ({"save_record"}, set())}
        self.assertEqual(
            list(candidates(caller, callee)), [("a.py", "b.py", "save_record", "call_first")]
        )
        self.assertEqual(
            list(candidates(callee, caller)), [("b.py", "a.py", "save_record", "definition_first")]
        )
        self.assertFalse(list(candidates({**caller, **callee}, callee)))

    @patch("replay_lab.qualification.git")
    def test_name_shared_by_distinct_source_files(self, git):
        git.return_value = (
            b"sha:a.py\0001\0def save_record(x):\nsha:tests/b.py\0002\0def save_record(y):\n"
        )
        self.assertTrue(unique_path(None, "sha", "save_record", "a.py"))
        git.return_value += b"sha:b.py\0002\0def save_record(z):\n"
        self.assertFalse(unique_path(None, "sha", "save_record", "a.py"))

    def test_future_reference_cannot_create_a_writer(self):
        r = dict(reader="c", earlier="b", cross_file="1", writer_available="0")
        cases = {"c": dict(project="p", reviewable="1")}
        (lead,) = review_leads(cases, [], [r])
        self.assertEqual((lead["reference"], lead["writer_eligible"]), ("later", 0))
        with self.assertRaises(ValueError):
            review_leads(cases, [r], [r])

    def test_public_frames_and_sample_do_not_select_on_tests(self):
        tasks = {r["id"]: r for r in read_archive(OUT / "replay.csv") if r["in_queue"] == "1"}
        leads = read_archive(OUT / "replay-cross-file.csv")
        summary = json.loads((OUT / "replay-qualification.json").read_text())
        self.assertEqual(sum(summary["queue_origins"].values()), len(tasks))
        self.assertEqual(summary["exportable"]["tasks"], 952)
        self.assertEqual(summary["repeated"]["tasks"], 59)
        self.assertEqual(summary["repeated"]["cross_candidates"], 0)
        self.assertEqual(len({r["reader"] for r in leads if r["writer_eligible"] == "1"}), 22)
        slots = {
            r["id"]: r
            for r in map(json.loads, (OUT / "replay-stream.jsonl").read_text().splitlines())
            if r["role"] == "reader"
        }
        for row in leads:
            reader = row["reader"]
            prev = tasks.get(row["earlier"])
            eligible = bool(prev and prev["writer_slot"] in slots[reader]["prior"])
            self.assertEqual(row["writer_eligible"], str(int(eligible)))
            self.assertEqual(tasks[reader]["twice"], "0")
            if row["callable"]:
                self.assertTrue(eligible)
                self.assertNotEqual(row["earlier_file"], row["reader_file"])
        sample = review_sample(tasks, leads)
        self.assertEqual(sheet(sample), (OUT / "replay-review-sample.csv").read_text())
        self.assertEqual(Counter(r["stratum"] for r in sample), {"audit": 100, "lead": 27})
        self.assertEqual(len({r["slot"] for r in sample}), 127)
        for t in tasks.values():
            t["twice"] = "1"
            t["opening_control"] = ""
        self.assertEqual(sample, review_sample(tasks, leads))
