import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pyarrow as pa
import pyarrow.parquet as pq

from replay_lab.catalog import describe, identifier, parquet_rows, read_one, reconcile, timestamp
from replay_lab.sources import LOCK, SHA, datasets


def row(n=7, **extras):
    return dict(
        dict(
            repo="Team/Project",
            instance_id=f"team__project-{n}",
            base_commit="a" * 40,
            problem_statement="original",
            created_at="2020-01-02T01:00:00Z",
            patch="code",
            test_patch="tests",
            FAIL_TO_PASS=["fails"],
            PASS_TO_PASS=["green"],
            pr_description="do this instead",
        ),
        **extras,
    )


class CatalogTests(unittest.TestCase):
    def test_lock(self):
        self.assertEqual(len(LOCK), 7)
        for entry in LOCK.values():
            self.assertRegex(entry["revision"], SHA)
            for name, sha in entry["files"].items():
                self.assertNotIn("..", name)
                self.assertRegex(sha, "^[a-f0-9]{64}$")
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(ValueError, "Missing or damaged"):
            datasets(Path(d))

    def test_mapping(self):
        self.assertEqual(identifier(row()), "team__project-7")
        for value in (
            row(repo="other/project"),
            row(instance_id="team__project-4#"),
            row(base_commit="HEAD"),
        ):
            with self.assertRaises(ValueError):
                identifier(value)
        self.assertEqual(timestamp(row()["created_at"]), timestamp("2020-01-02 01:00:00"))
        self.assertEqual(timestamp(row()["created_at"]), timestamp("2020-01-02T00:00:00-01:00"))

    def test_variant_conflicts_cross_ids_and_read_boundary(self):
        examples = [
            row(),
            row(8, problem_statement="second"),
            row(9, patch="other"),
            row(10, patch="p", problem_statement="  ", PASS_TO_PASS=[]),
        ]
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            files = []
            for name, rs in (("bench", examples), ("verified", [row(PASS_TO_PASS=["different"])])):
                path = base / (name + ".parquet")
                pq.write_table(pa.Table.from_pylist(rs), path)
                files.append((name, path, None, None))
            with patch("replay_lab.catalog.inputs", return_value=files):
                recs = list(reconcile((describe(*args) for args in parquet_rows(base, labels=True)), {}))
                ten, a, b, c = recs
                self.assertEqual(set(ten["flags"]), {"blank", "no_regression_controls"})
                self.assertEqual(a["sources"], ["verified", "bench"])
                self.assertEqual(a["conflicts"], ["PASS_TO_PASS"])
                self.assertEqual(set(a["flags"]), {"reused_fix", "repeated_request", "variant"})
                self.assertEqual(b["flags"], ["reused_fix"])
                self.assertEqual(c["flags"], ["repeated_request"])
                self.assertEqual(read_one(base, b)["problem_statement"], "second")
                self.assertEqual(
                    set(read_one(base, b)), {"problem_statement", "instance_id", "base_commit"}
                )
                self.assertEqual(read_one(base, b, grading=True)["FAIL_TO_PASS"], ["fails"])
                with self.assertRaisesRegex(ValueError, "no longer matches"):
                    read_one(base, dict(b, request="bogus"))

    def test_crosses_batch_boundary_and_ignores_pr_description(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "v2.parquet"
            pq.write_table(pa.Table.from_pylist([row(n) for n in range(135)]), path)
            with patch("replay_lab.catalog.inputs", return_value=[("v2", path, None, None)]):
                subset = set(["team__project-129"])
                [(_, _, idx, r)] = list(parquet_rows(Path(d), select=subset))
                self.assertEqual(idx, 129)
                self.assertNotIn("pr_description", r)
                self.assertNotIn("PASS_TO_PASS", r)
