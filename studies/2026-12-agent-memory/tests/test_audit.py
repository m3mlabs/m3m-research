import unittest

from memory_lab.audit import FIELDS, attach, packets


class Audit(unittest.TestCase):
    def test_mask_and_rejoin_duplicates(self):
        rows = {}
        for i, arm in enumerate(["writer", "bare", "writer"]):
            rows["hosted", arm, i] = dict(
                memories=[dict(spans=["jobs/reminders.py:4"], reason="throttle at 15")],
                confidential="other data",
            )
        rows["hosted", "bare", 3] = dict(memories=[])
        masked = packets(rows)
        self.assertEqual(len(masked), 1)
        self.assertNotIn("confidential", str(masked))
        self.assertNotIn("bare", str(masked))
        labels = {k: dict.fromkeys(FIELDS, True) | {"note": "Supported."} for k in masked}
        summary = attach(rows, labels)
        self.assertEqual(summary["writer"]["conversation"]["complete"], 2)
        self.assertEqual(summary["bare"]["conversation"]["reviews"], 2)
        self.assertEqual(summary["bare"]["conversation"]["writes"], 1)
        with self.assertRaises(ValueError):
            attach(rows, {})
        labels[next(iter(labels))]["grounded"] = None
        with self.assertRaises(ValueError):
            attach(rows, labels)
