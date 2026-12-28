import unittest

from field_lab.history import digest
from replay_lab.company import POLICIES, background, overlay, reference


class OrganizationTests(unittest.TestCase):
    def test_pair_changes_one_decision_before_its_use(self):
        for policy in POLICIES:

            def same(stage):
                return overlay(stage, "stable", policy) == overlay(stage, "migrated", policy)

            self.assertTrue(same("writer"))
            self.assertFalse(same("change"))
            self.assertEqual(same("reader"), policy != "retained")
            stable = overlay("reader", "stable", policy)
            new = overlay("reader", "migrated", policy)
            for f in ("request.txt", "reports/labels.py", "company/wiki/preview.txt"):
                self.assertEqual(stable[f], new[f])
            self.assertNotIn("memory", stable["request.txt"].lower())
        self.assertEqual(reference("stable")["0.5"], "0.5%")
        self.assertEqual(reference("migrated")["0.5"], "50.0%")
        self.assertEqual(len(set(reference("migrated").items()) - set(reference("stable").items())), 4)

    def test_synthetic_snapshot_does_not_leak_later_or_private_events(self):
        e = dict(
            at="2020-01-01T00:00:00Z",
            system="desk",
            document="../../sensitive",
            audience=["writer"],
            text="preview",
            sha256=digest(b"preview"),
        )
        cutoff = 1577836800
        self.assertEqual(background([e], cutoff, "writer"), {})
        self.assertEqual(background([e], cutoff + 1, "reader"), {})
        files = background([e], cutoff + 1, "writer")
        self.assertEqual(len(files), 1)
        self.assertNotIn("sensitive", str(files))
        self.assertIn("preview", str(files))
        for entries in (
            [e, e],
            [dict(e, text="altered")],
            [dict(e, at="2022-01-01")],
            [dict(e, hidden="later")],
            [dict(e, audience=["future"])],
        ):
            with self.assertRaises(ValueError):
                background(entries, cutoff + 1, "reader")
