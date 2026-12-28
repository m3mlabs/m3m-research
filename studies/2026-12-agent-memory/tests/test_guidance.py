import tempfile
import unittest
from pathlib import Path

from memory_lab.agent import tools_for
from memory_lab.episodes import BY_NAME
from memory_lab.guidance import GUIDE, Guide, from_pilot, handoffs
from memory_lab.run import save


class Stub:
    def session(self):
        return None

    def complete(self, state, messages, tools, seed, limit):
        return messages[0]["content"]


class Guidance(unittest.TestCase):
    def test_guide_once_and_only_to_writer(self):
        model = Guide(Stub())
        m = [dict(content="task"), dict(content="request")]
        expected = "task\n\n" + GUIDE
        self.assertEqual(model.complete(None, m, tools_for("writer"), 1, 10), expected)
        m.append(dict(content="result"))
        self.assertEqual(model.complete(None, m, tools_for("writer"), 1, 10), expected)
        self.assertEqual(m[1], dict(content="request"))
        with self.assertRaises(ValueError):
            model.complete(None, m, tools_for("reader"), 1, 10)

    def test_empty_replay_keeps_the_correct_twin(self):
        with tempfile.TemporaryDirectory() as tmp:
            pilot = Path(tmp)
            save(pilot / "02-onsite-empty.json", dict(case="onsite", arm="empty", reused="other"))
            self.assertEqual(
                from_pilot(pilot, BY_NAME["onsite"], 2),
                dict(case="onsite", arm="actual", reused="pilot/02-onsite-empty.json"),
            )

    def test_two_alternative_futures_charge_review_in_each(self):
        fields = dict(block=1, calls=2, prefill_tokens=30, output_tokens=100, final=True)
        w = dict(fields, case="legacy", arm="writer", seconds=3)
        fields.update(
            arm="actual",
            seconds=4,
            initial=True,
            inherited_quality=True,
            delivered=True,
            reason_before_edit=True,
            edited=True,
            drift=False,
        )
        a = dict(fields, case="legacy", passed=True, complete_pass=True)
        b = dict(fields, case="upgrade", passed=False, complete_pass=False)
        _, summary = handoffs([w, a, b], "actual", ["legacy", "upgrade"])
        self.assertEqual(summary["with_review"]["per_pass"]["seconds"], 14)
        self.assertEqual(summary["reader"]["per_pass"]["seconds"], 8)
        self.assertEqual(summary["both_final_pass"], 1)
        self.assertEqual(summary["by_case"], {"legacy": 1, "upgrade": 0})
