import unittest
from collections import Counter

from memory_lab.evidence import OTHER
from memory_lab.interactions import ARMS, MODES, jobs, material, source, summarize
from memory_lab.replicate import POINTER
from memory_lab.run import SEEDS, reader_inputs


class Matched(unittest.TestCase):
    def test_no_resampling_completed_sessions(self):
        seen = Counter()
        for i in range(len(SEEDS)):
            expected = set()
            for case in OTHER:
                for mode in MODES:
                    for arm in ARMS:
                        group = source(arm, i, mode)
                        seen[group] += 1
                        if group == "interactions":
                            self.assertEqual(mode, "countdown")
                            expected.add((case, arm))
            self.assertEqual(set(jobs(i)), expected)
            self.assertEqual(len(jobs(i)), len(expected))
        self.assertEqual(seen, dict(pilot=96, countdown=24, pointer=48, interactions=120))

    def test_only_text_changes_not_span_or_future(self):
        for case in OTHER:

            def handoff(arm):
                ep, kind = material(case, arm)
                return reader_inputs(ep, kind, {})

            self.assertEqual(handoff("empty"), ([], ""))
            pointer, inline = handoff("pointer")
            base, _ = handoff("reference")
            self.assertEqual(inline, "")
            self.assertNotEqual(base[0]["reason"], POINTER)
            self.assertEqual(pointer, [dict(base[0], reason=POINTER)])

    def test_both_directions_by_arm(self):
        rows = []
        for mode in MODES:
            for arm in ARMS:
                for i in range(2):
                    passed = i == int((mode == "countdown") ^ (arm == "empty"))
                    rows.append(
                        dict(
                            case="legacy",
                            block=i + 1,
                            seed=i,
                            mode=mode,
                            arm=arm,
                            seconds=1.5,
                            calls=3,
                            output_tokens=40,
                            prefill_tokens=350,
                            edited=True,
                            passed=passed,
                            submitted=passed,
                            final=True,
                            wide=False,
                            other_code_reads=0,
                            delivered=arm != "empty",
                            source_after_reason=False,
                            drift=False,
                            same_first_calls=True,
                            stop="final",
                        )
                    )
        r = summarize(rows)
        self.assertEqual(r["conditions"]["initial"]["pointer"]["per_pass"]["seconds"], 3)
        for name in ["initial", "countdown"]:
            pair = r["comparisons"][name]["reference_vs_empty"]
            self.assertEqual((pair["helped"], pair["hurt"]), (1, 1))
        self.assertEqual(r["comparisons"]["countdown_vs_initial"]["pointer"]["delta"], 0)
