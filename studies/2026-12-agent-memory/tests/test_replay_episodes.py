import csv
import json
import unittest
from collections import Counter
from pathlib import Path

from replay_lab.availability import read_changes
from replay_lab.episodes import assemble, build, compare, score, unique

OUT = Path(__file__).resolve().parents[1] / "results"


class EpisodeTests(unittest.TestCase):
    def test_historical_sequence_rebuilds_without_overlapping_handoffs(self):
        jobs = build(OUT, True)
        self.assertEqual(sorted(Counter(r["project"] for r in jobs).values()), [15, 15, 29])
        earlier = {}
        links = 0
        for job in jobs:
            prior = job["allowed_earlier_jobs"].split("|") if job["allowed_earlier_jobs"] else []
            for k in prior:
                self.assertLess(earlier[k]["integrated"], job["opened"])
                self.assertEqual(earlier[k]["project"], job["project"])
            links += len(prior)
            earlier[job["id"]] = job
        self.assertEqual(links, 614)
        self.assertFalse(earlier["hypothesisworks__hypothesis-2366"]["allowed_earlier_jobs"])
        self.assertIn(
            "s-knibbs__dataclasses-jsonschema-86",
            earlier["s-knibbs__dataclasses-jsonschema-88"]["allowed_earlier_jobs"],
        )
        self.assertIn(
            "s-knibbs__dataclasses-jsonschema-110",
            earlier["s-knibbs__dataclasses-jsonschema-135"]["allowed_earlier_jobs"],
        )

    def test_updated_evidence_retains_all_strict_handoffs(self):
        with (OUT / "replay.csv").open() as f:
            tasks = list(csv.DictReader(f))
        events = list(map(json.loads, (OUT / "replay-stream.jsonl").read_text().splitlines()))
        deltas = read_changes(OUT)
        self.assertEqual(len(deltas), 76)
        self.assertEqual(sum(bool(d["additional"]) for d in deltas.values()), 37)
        old = assemble(tasks, events, {})
        new = assemble(tasks, events, deltas)
        self.assertEqual(sum(a != b for a, b in zip(old, new, strict=True)), 6)
        for a, b in zip(old, new, strict=True):
            self.assertEqual(a["checkout"], b["checkout"])
            self.assertTrue(
                set(a["allowed_earlier_jobs"].split("|")) - {""}
                <= set(b["allowed_earlier_jobs"].split("|"))
            )
        r = deltas["s-knibbs__dataclasses-jsonschema-88"]
        r["additional"] = "s-knibbs__dataclasses-jsonschema-101"
        with self.assertRaises(ValueError):
            assemble(tasks, events, deltas)
        r["previous_hash"] = "outdated"
        with self.assertRaises(ValueError):
            assemble(tasks, events, deltas)

    def test_cannot_transfer_grade_to_other_checkout(self):
        with (OUT / "replay.csv").open() as f:
            tasks = list(csv.DictReader(f))
        events = list(map(json.loads, (OUT / "replay-stream.jsonl").read_text().splitlines()))
        row = next(r for r in tasks if r["twice"] == "1" and r["in_queue"] == "1")
        row["opening_base"] = "new"
        with self.assertRaises(ValueError):
            assemble(tasks, events, {})

    def test_cost_free_binary_score_and_persistence_difference(self):
        jobs = [dict(id=k, project=p) for k, p in zip("abc", "XXY", strict=True)]
        baseline = dict(a=False, b=False, c=True)
        self.assertEqual(score(jobs, baseline)["overall"], 0.5)
        arms = dict(
            base_reset=baseline,
            base_persist=baseline,
            trained_reset=dict(baseline, a=True),
            trained_persist=dict(baseline, a=True, b=True),
        )
        result = compare(jobs, arms)
        self.assertEqual(result["change_in_persistence_gain"], 0.25)
        self.assertEqual(result["persistence"]["trained"]["wins"], 1)
        arms["trained_persist"] = dict(arms["trained_reset"])
        self.assertEqual(compare(jobs, arms)["change_in_persistence_gain"], 0)
        arms["trained_persist"]["c"] = False
        self.assertEqual(compare(jobs, arms)["persistence"]["trained"]["losses"], 1)
        self.assertEqual(compare(jobs, arms)["change_in_persistence_gain"], -0.5)
        with self.assertRaises(ValueError):
            compare(jobs, {"base_reset": baseline})

    def test_reject_duplicate_partial_extra_and_unresolved_grades(self):
        with self.assertRaises(ValueError):
            json.loads('{"a":true,"a":false}', object_pairs_hook=unique)
        job = dict(id="a", project="project")
        for grades in ({}, dict(a=True, b=True), dict(a=None), dict(a="timeout"), dict(a=1), ["a"]):
            with self.assertRaises(ValueError):
                score([job], grades)
        with self.assertRaises(ValueError):
            score([job, job], dict(a=True))
