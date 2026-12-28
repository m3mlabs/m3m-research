import unittest

from memory_lab.disposition import analyze, decision, packet


class Disposition(unittest.TestCase):
    def test_limited_verdict_extension(self):
        self.assertEqual(decision("**Decision: HOLD** — pending"), "HOLD")
        self.assertEqual(decision("Decision: **KEEP**"), "KEEP")
        self.assertEqual(decision("I cannot decide. REMOVE?"), "missing")
        self.assertEqual(decision("HOLDING"), "missing")

    def test_correct_judgment_needs_evidence_and_state(self):
        grade = dict(
            correct=True,
            canonical=False,
            inspect_restatement=True,
            saw_code=True,
            saw_inventory=True,
            saw_prior=True,
            accepted=True,
            verified=False,
            drift=False,
            original_recalled=False,
        )
        row = dict(
            grade=grade,
            answer="HOLD",
            variant="pending",
            arm="directed",
            stop="final",
            after=dict(entries=[dict(reason="unverified")], hook="unverified", start=""),
        )
        with self.assertRaises(ValueError):
            analyze([row], {})
        labels = {packet(row)[0]: dict(appropriate=True, note="Qualified")}
        self.assertEqual(analyze([row], labels)["all"]["with_review"], 1)
        grade["saw_inventory"] = False
        self.assertEqual(analyze([row], labels)["all"]["with_review"], 0)
