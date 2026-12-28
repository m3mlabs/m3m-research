import tempfile
import unittest
from pathlib import Path

from replay_lab.desk import blank, evidence, response


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(
            tree="checked",
            slot="alias",
            role="writer",
            case="sensitive",
            documents="digest",
            commit="version",
            prior=["hidden"],
        )

    def test_form_does_not_leak_labels_and_allows_abstention(self):
        form = blank(self.row)
        self.assertNotIn("hidden", str(form))
        self.assertNotIn("sensitive", str(form))
        self.assertNotIn("version", str(form))
        with self.assertRaises(ValueError):
            response(self.row, form, Path("."))
        form["assessments"][0].update(decision="abstain", reason="No ongoing constraint")
        saved = response(self.row, form, Path("."))
        self.assertEqual(saved["commit"], "version")
        form["assessments"][0].update(decision="restricted", claim="detail")
        with self.assertRaises(ValueError):
            response(self.row, form, Path("."))
        with self.assertRaises(ValueError):
            blank(dict(self.row, tree="unsafe_link"))

    def test_evidence_path_bounds_and_content_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "request.txt").write_text("Task\n\nLimit\n")
            (root / "discussion.txt").write_text("Example")
            span = dict(path="request.txt", first=3, last=3)
            self.assertEqual(len(evidence(root, span)["sha256"]), 64)
            for loc in (
                dict(span, first=1, last=4),
                dict(span, first=0),
                dict(span, first=True),
                dict(span, path="repo/../../private"),
                dict(span, path="repo/.git/config"),
                dict(span, first=2, last=2),
                dict(span, path="."),
            ):
                with self.assertRaises(ValueError):
                    evidence(root, loc)
            row = dict(self.row, role="reader")
            form = blank(row)
            a = form["assessments"][0]
            a.update(
                decision="explicit",
                claim="Limit",
                consumer="CLI",
                consequence="Broken integration",
                check="Review threshold",
                reason="Contract",
                evidence=[span],
            )
            self.assertEqual(response(row, form, root)["assessments"][0]["evidence"][0]["first"], 3)
            a["evidence"] = [dict(path="discussion.txt", first=1, last=1)]
            with self.assertRaises(ValueError):
                response(row, form, root)
