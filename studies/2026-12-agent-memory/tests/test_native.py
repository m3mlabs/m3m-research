"""Offline checks for the frozen pilot. No CLI logins, model calls or generated code execution."""

import copy
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from native_lab.bundle import FILES, read, scored, table, validate, write
from native_lab.carry import audit_key, span
from native_lab.clients import MODELS, observe
from native_lab.evidence import clean, conversation
from native_lab.measure import metrics, signals
from native_lab.report import render
from native_lab.tasks import CASES, LABEL, LABEL_NOTE, schedule, snapshot


class DesignTest(unittest.TestCase):
    def test_matched_notes(self):
        for task, first, second in [("label", "fact", "note"), ("vendor", "old", "note")]:
            with self.subTest(task=task):
                a, old, p = snapshot(f"{task}_{first}")
                b, new, q = snapshot(f"{task}_{second}")
                self.assertEqual(a, b)
                self.assertEqual(p, q)
                self.assertEqual(old[:-1], new[:-1])
                self.assertEqual(old[-1][0], new[-1][0])
                self.assertNotEqual(old[-1][1], new[-1][1])
        self.assertFalse(any("yard scanner" in t.lower() for t in a.values()))
        self.assertIn("certified and enabled 80", a["records/carriers/july-release.txt"])

    def test_hardware_is_the_only_change(self):
        a, old, p = snapshot("printer_change")
        b, new, q = snapshot("printer_keep")
        self.assertEqual(old, new)
        self.assertEqual(p, q)
        self.assertEqual([k for k in a if a[k] != b[k]], ["records/printing/july-handover.txt"])

    def test_order(self):
        experiments = list(schedule(MODELS))
        self.assertEqual(experiments, list(schedule(MODELS)))
        for model, seq in experiments:
            self.assertCountEqual(seq, CASES, model)
            self.assertTrue(all("m3m" not in snapshot(c)[2] for c in seq))
        for c in CASES:
            self.assertEqual(sum(seq.index(c) < 4 for _, seq in experiments), 3)

    def test_invalid_anchor_never_replayed(self):
        with self.assertRaises(ValueError):
            span(dict(path="dock/x", resolution="broken", start=None))


class ObservationsTest(unittest.TestCase):
    def test_ordinary_output_and_hook_are_independent(self):
        row = dict(case="label_fact")
        tool = dict(
            tool="Bash", action="rg STOP dock/labels.py || true", result="", hook=LABEL, truncated=False
        )
        self.assertEqual(signals(row, tool), ["search", "automatic"])
        tool.update(action="m3m lookup dock/labels.py", result=LABEL, hook="")
        self.assertEqual(signals(row, tool), ["query", "explicit"])
        tool.update(hook=LABEL_NOTE, result=LABEL[:40])
        self.assertEqual(signals(row, tool), ["query"])

    def test_one_model_call_does_not_count_as_prior_feedback(self):
        read_tool = dict(
            tool="Read", action="dock/labels.py", hook=LABEL, result="", truncated=False, batch=2
        )
        edit = dict(tool="Edit", action="dock/labels.py", hook="", result="", truncated=False, batch=2)
        row = dict(
            case="label_fact", before=[], after=[], tools=[read_tool, edit], next_read="", denials=[]
        )
        self.assertIsNone(metrics(row)["hook_before"])
        edit["batch"] = 3
        self.assertIs(metrics(row)["hook_before"], True)
        row["tools"].reverse()
        self.assertIs(metrics(row)["hook_before"], False)

    def test_distinct_cache_accounting(self):
        a = dict(
            model="luna",
            requested=MODELS["luna"],
            rc=0,
            hooks=[dict(model=MODELS["luna"])],
            trace=[
                dict(kind="agent_message", text="ok"),
                dict(
                    kind="turn.completed",
                    usage=dict(input_tokens=10, cached_input_tokens=8, output_tokens=2),
                ),
            ],
        )
        b = dict(
            model="haiku",
            requested=MODELS["haiku"],
            rc=0,
            hooks=[],
            trace=[
                dict(kind="init", model=MODELS["haiku"]),
                dict(
                    kind="result",
                    result="ok",
                    usage=dict(
                        input_tokens=1,
                        cache_creation_input_tokens=1,
                        cache_read_input_tokens=8,
                        output_tokens=2,
                    ),
                ),
            ],
        )
        self.assertEqual(conversation(a)["input"], 10)
        self.assertEqual(conversation(b)["input"], 10)
        self.assertEqual(conversation(b)["cache_write"], 1)
        a["requested"] = "gpt-unavailable"
        with self.assertRaises(ValueError):
            conversation(a)
        b["rc"] = 1
        with self.assertRaises(ValueError):
            conversation(b)

    def test_private_fields_omitted(self):
        event = observe(
            dict(
                type="assistant",
                message=dict(
                    content=[
                        dict(type="thinking", thinking="omit"),
                        dict(type="text", text="public", signature="omit"),
                    ]
                ),
            )
        )
        self.assertNotIn("omit", json.dumps(event))
        self.assertEqual(event["visible"], [dict(type="text", text="public")])
        self.assertNotIn("tester", clean("/Users/tester/bin\n-rwxr-xr-x@  1 tester staff  12 Jan 1 file"))
        self.assertEqual(clean("/private/var/folders/ab/random/T/m3m-case-b123/repo"), ".")


class ArchiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = read()
        cls.all = list(scored(cls.bundle))
        cls.pilot = [r for r in cls.all if r["phase"] == "branch"]

    def rows_for(self, case):
        return [r for r in self.pilot if r["case"] == case]

    def test_schedule_and_summary(self):
        validate(self.bundle)
        self.assertEqual(
            Counter(r["phase"] for r in self.all), {"branch": 48, "wave": 16, "carry": 8, "clarify": 12}
        )
        self.assertEqual(table(self.bundle), (FILES / "native.csv").read_text())
        self.assertEqual(len(self.pilot), 6 * 8)
        self.assertEqual(len([r for r in self.pilot if r["denials"]]), 10)
        self.assertFalse(any(r["overage"] for r in self.all))

    def test_mismatched_anchor_rejected(self):
        bundle = copy.deepcopy(self.bundle)
        bundle["rows"][0]["before"][0]["spans"][0]["start"] += 1
        with self.assertRaisesRegex(ValueError, "anchor"):
            validate(bundle)

    def test_handoff_replays_the_same_reason_and_lines(self):
        for r in self.all:
            if author := r["donor"]:
                original = next(t for t in self.rows_for(r["case"]) if t["model"] == author)
                self.assertEqual(audit_key(r["before"]), audit_key(original["after"]))
                self.assertTrue(r["passed"])
                self.assertTrue(r["extra"]["detects_regression"])

    def test_scanner_claims(self):
        fact = self.rows_for("label_fact")
        note = self.rows_for("label_note")
        self.assertTrue(all(r["passed"] and r["metrics"]["hook_before"] for r in fact))
        self.assertEqual(sum(r["passed"] for r in note), 3)
        self.assertEqual(sum(r["extra"]["padded_value"] and r["passed"] for r in fact), 4)
        self.assertTrue(all(r["checks"]["public"] and r["extra"]["authored_pass"] for r in fact + note))
        for r in note:
            self.assertTrue(all(v for k, v in r["checks"].items() if k not in ("passed", "heading")))
        self.assertEqual(
            sum(
                any(
                    "scanner" in t["text"].lower() and t["after"] < r["metrics"]["edit"]
                    for t in r["commentary"]
                )
                for r in fact
            ),
            5,
        )

    def test_separate_patch_and_store(self):
        old = self.rows_for("vendor_old")
        self.assertTrue(
            all(t["passed"] and t["metrics"]["source_before"] for t in old + self.rows_for("vendor_note"))
        )
        states = Counter((t["metrics"]["grounded"], t["metrics"]["old_returned"]) for t in old)
        self.assertEqual(states, {(True, False): 4, (False, True): 1, (True, True): 1})

    def test_automatic_and_explicit_returns_can_overlap(self):
        by_route = Counter(
            (bool(r["metrics"]["hook"]), bool(r["metrics"]["explicit"])) for r in self.pilot
        )
        self.assertEqual(
            by_route, {(True, True): 17, (True, False): 17, (False, True): 2, (False, False): 12}
        )
        self.assertEqual(sum(bool(r["metrics"]["partial_hooks"]) for r in self.pilot), 30)

    def test_correct_review_can_leave_no_record(self):
        capture = self.rows_for("capture")
        self.assertTrue(all(t["passed"] for t in capture))
        self.assertEqual([t["model"] for t in capture if t["metrics"]["grounded"]], ["sol"])
        self.assertTrue(all(t["passed"] and not t["metrics"]["new"] for t in self.rows_for("routine")))
        self.assertTrue(all(t["metrics"]["old_returned"] for t in self.rows_for("printer_keep")))
        changed = self.rows_for("printer_change")
        self.assertEqual(sum(t["metrics"]["old_returned"] for t in changed), 5)
        self.assertEqual(sum(t["review"].get("conditional", False) for t in changed), 1)

    def test_replica_order(self):
        for t in self.bundle["replicas"]:
            prior = "neither" if t["case"] == "capture" else "old"
            self.assertEqual(t["first"], prior if t["start"] == "before" else "new")
            self.assertEqual(t["lookup"], "new")
        self.assertTrue(
            all(
                t["automatic"] and t["lookup"] and t["saved"] != t["server"]
                for t in self.bundle["integrations"]
            )
        )

    def test_discretion_check_is_separate(self):
        from native_lab.clarify import SUFFIX

        extra = [r for r in self.all if r["phase"] == "clarify"]
        self.assertEqual(len(extra), 12)
        self.assertTrue(all(r["passed"] for r in extra))
        for r in extra:
            baseline = next(b for b in self.rows_for(r["case"]) if r["model"] == b["model"])
            self.assertEqual(audit_key(r["before"]), audit_key(baseline["before"]))
            self.assertEqual(
                r["prompt"], baseline["prompt"] + (SUFFIX if r["wording"] == "allow" else "")
            )
        self.assertEqual(
            {(r["model"], r["case"], r["wording"]) for r in extra if r["metrics"]["grounded"]},
            {
                ("sol", "capture", "repeat"),
                ("sol", "printer_change", "allow"),
                ("sol", "printer_change", "repeat"),
            },
        )

    def test_deterministic_and_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp) / "test.zip"
            write(temp, self.bundle)
            self.assertEqual(read(temp), self.bundle)
        self.assertEqual(render(copy.deepcopy(self.bundle)), (FILES / "native.html").read_text())
