import unittest

from memory_lab.episodes import BASE, BY_NAME
from memory_lab.measure import (
    KEY_LINES,
    cell,
    covers_lines,
    exact,
    m3m_action,
    paired,
    reader_metrics,
    writer_metrics,
)


class Measurement(unittest.TestCase):
    def test_same_mean_opposite_signal(self):
        hard = cell([0] * 8)
        easy = cell([1] * 8)
        mixed = cell([1, 0] * 4)
        self.assertEqual((hard["k"] + easy["k"]) / 2, mixed["k"])
        self.assertEqual(hard["mixed4"] + easy["mixed4"], 0)
        self.assertAlmostEqual(mixed["mixed4"], 68 / 70, places=4)
        self.assertEqual(cell([1] + [0] * 7)["mixed4"], 0.5)

    def test_exact_endpoints_remain_uncertain(self):
        self.assertEqual(exact(0, 8), [0, 0.3694])
        self.assertEqual(exact(8, 8), [0.6306, 1])
        self.assertEqual(exact(4, 8), [0.157, 0.843])

    def test_paired_cancellation_is_reported(self):
        r = paired([0, 1, 0, 1], [0, 1, 1, 0])
        self.assertEqual(r["helped"], r["hurt"])
        self.assertEqual(r["hurt"], 1)
        self.assertEqual(r["delta"], 0)
        self.assertRaises(ValueError, paired, [0], [])

    def test_counts_are_not_exposure(self):
        ep = BY_NAME["parallel"]
        event = dict(
            name="read", hook="1 mem, not shown", output="partition", turn=1, error=False, delivered=True
        )
        row = dict(arm="reference", grade={"pass": False}, actions=[event])
        self.assertFalse(reader_metrics(ep, row, {})["delivered"])
        event["hook"] = ep.reason
        self.assertTrue(reader_metrics(ep, row, {})["delivered"])
        event["delivered"] = False
        self.assertFalse(reader_metrics(ep, row, {})["delivered"])

    def test_follow_up_cannot_precede_same_turn_edit(self):
        ep = BY_NAME["parallel"]
        event = dict(name="read", hook=ep.reason, output="", turn=1, error=False, delivered=True)
        edit = dict(name="edit", hook="", output="", turn=1, error=False, delivered=True)
        row = dict(arm="reference", grade={"pass": False}, actions=[event, edit])
        self.assertFalse(reader_metrics(ep, row, {})["before"])
        edit["turn"] = 2
        self.assertTrue(reader_metrics(ep, row, {})["before"])

    def test_coverage_can_span_multiple_mems(self):
        ep = BY_NAME["provision"]
        row = dict(actions=[], memories=[{"spans": [s]} for s in ep.anchors])
        self.assertTrue(writer_metrics(ep, row)["coverage"])
        row["memories"].pop()
        self.assertTrue(writer_metrics(ep, row)["focus"])
        self.assertFalse(writer_metrics(ep, row)["coverage"])

    def test_line_coverage_is_stricter_than_file_coverage(self):
        for name, targets in KEY_LINES.items():
            ep = BY_NAME[name]
            self.assertTrue(covers_lines(ep, [dict(spans=ep.anchors)]), name)
            self.assertTrue(covers_lines(ep, [dict(spans=list(targets))]), name)
            for path, lines in targets.items():
                for line in lines:
                    self.assertTrue(BASE[path].splitlines()[line - 1].strip())
        ep = BY_NAME["parallel"]
        row = dict(actions=[], memories=[dict(spans=["billing/queue.py:2", "records/INC-174.txt:3"])])
        self.assertTrue(writer_metrics(ep, row)["coverage"])
        self.assertFalse(writer_metrics(ep, row)["lines"])

    def test_help_and_failed_maintenance_do_not_count_as_success(self):
        e = dict(name="m3m", args={"command": "m3m update --help"}, output="Usage", error=False)
        self.assertEqual(m3m_action(e), (None, False))
        e["args"]["command"] = "m3m retire m-abcdef"
        e["output"] = "exit 2: Expected token"
        self.assertEqual(m3m_action(e), ("retire", False))
        e["args"]["command"] = "m3m link --replaces m-abcdef api/limits.py"
        e["output"] = "m-abc123"
        self.assertEqual(m3m_action(e), ("replace", True))
