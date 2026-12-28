import csv
import json
import unittest

from replay_lab.julia import CHANGES, EXPECTED, MODES, parse, validate
from replay_lab.julia_window import join, window
from replay_lab.sources import HERE


def output():
    return "CHECK\trequest\ttrue\nCHECK\tmessage\ttrue\n" + "".join(
        f"CHECK\t{k}_{mode}\t{v}\n" for k, v in EXPECTED.items() for mode in MODES
    )


class JuliaChecks(unittest.TestCase):
    def test_window_requires_complete_chronological_assignments(self):
        base = HERE.parent / "results"
        events = map(json.loads, (base / "replay-stream.jsonl").read_text().splitlines())
        readers = {e["id"]: e for e in events if e["role"] == "reader"}
        with (base / "replay.csv").open() as f:
            pool = list(csv.DictReader(f))
        jobs = window(pool, readers, {})
        self.assertEqual([r["id"] for r in jobs[:-1]], jobs[-1]["allowed_earlier_jobs"].split("|"))
        with (base / "replay-julia.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(join(jobs, rows)), len(CHANGES))
        with self.assertRaises(ValueError):
            join(jobs, [dict(rows[0], revision="other"), *rows[1:]])
        readers[jobs[-1]["id"]]["prior"] = []
        with self.assertRaises(ValueError):
            window(pool, readers, {})

    def test_reject_duplicate_missing_and_malformed_checks(self):
        parsed = parse(output())
        self.assertEqual(parsed["function_comment_all"], "block")
        self.assertEqual(parsed["function_comment_statement"], "block")
        for value in [output() * 2, output().split("\n", 1)[1], output().replace("other", "unknown")]:
            with self.assertRaises(ValueError):
                parse(value)

    def test_requests_must_flip_and_repeat_without_losing_final_checks(self):
        once = [
            dict(parse(output()), pr=n, stage=stage, request=str(stage == "landed").lower())
            for n in CHANGES
            for stage in ("parent", "landed")
        ]
        self.assertEqual(validate(once * 2), once)
        with self.assertRaises(ValueError):
            validate(once)
        wrong = [dict(once[0], request="true"), *once[1:]]
        with self.assertRaises(ValueError):
            validate(wrong * 2)
        with self.assertRaises(ValueError):
            validate(once + wrong)
        with self.assertRaises(ValueError):
            validate([*once[:-1], dict(once[-1], let_comment_all="none")] * 2)
