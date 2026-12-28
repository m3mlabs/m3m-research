import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from memory_lab.archive import Archive, anchor, record
from memory_lab.historical import experiment, score
from memory_lab.replay import DOCTOR, NOTE, Frozen, historical_cli, range_for
from memory_lab.transfer import analyze
from memory_lab.workspace import ROOT


def corpus():
    files = {
        DOCTOR: "".join(f"// Realistic function {i} with a check.\n" for i in range(1, 535)),
        "docs/design/setup.md": "".join(f"Paragraph about setup {i}.\n" for i in range(1, 40)),
        NOTE: "Release note\nImportant detail\nAn example follows\n",
    }
    background = [dict(spans=[DOCTOR + ":1-2"], reason="Existing note")]
    return Archive(
        files,
        {**files, "history/review.txt": "Review time\n"},
        {**files, "history/future.txt": "Later\n"},
        background,
        [],
    )


class Fixed:
    def session(self):
        return {}

    def complete(self, state, messages, tools, seed, limit):
        if not state:
            state["called"] = True
            if "Review the diagnostic part" in messages[1]["content"]:
                output = '<tool_call><function=m3m><parameter=command>link src/cli/doctor.rs:175 --reason "Workspace must stay last."</parameter></function></tool_call>'
            else:
                output = "<tool_call><function=read><parameter=path>src/cli/doctor.rs:173-176</parameter></function></tool_call>"
        else:
            output = "PASS"
        return output, dict(generated=10, prefill=20, finish="stop")


class Historical(unittest.TestCase):
    def test_cleanup_and_unique_hunk(self):
        self.assertNotIn(
            "user@", record("c" * 40, "topic", "One claim.\n\nSigned-off-by: Me <user@example.org>")
        )
        line = "Calendar integration must preserve line endings."
        dup = "Duplicated calendar convention and condition."
        files = {"src/logic.rs": f"{dup}\n{dup}\n{line}\n"}
        patch = f"diff --git a/src/logic.rs b/src/logic.rs\n+++ b/src/logic.rs\n@@ -1 +1,2 @@\n+{dup}\n+{line}\n"
        self.assertEqual(anchor(patch, "Calendar integration", files, {}), "src/logic.rs:3-3")

    def test_selection_boundary(self):
        files = corpus().before
        for cmd in (
            "update m-abcdef --keep-reason",
            "link ../repo --reason new",
            "status --json",
            "show x",
            "lookup .git/config",
            "lookup " + DOCTOR + ":1-999",
        ):
            with self.assertRaises(ValueError):
                historical_cli(cmd, files)
        self.assertEqual(range_for(DOCTOR + ":20", files), (DOCTOR, 20, 20))
        self.assertEqual(
            historical_cli("lookup " + DOCTOR + ":24-26", files), ["lookup", DOCTOR + ":24-26"]
        )

    def test_store_isolation_and_matching_reads(self):
        a = corpus()
        with closing(Frozen(a, ROOT / "m3m")) as base, closing(Frozen(a, ROOT / "m3m", base)) as w:
            w.begin("reviewer")
            self.assertNotIn("history/future.txt", w.files)
            self.assertIn("Existing note", w.act("read", dict(path=DOCTOR + ":1-2")))
            w.act("m3m", dict(command="m3m link " + DOCTOR + ':175 --reason "Stored here"'))
            self.assertEqual(len(w.entries()), 2)
            self.assertEqual(len(base.entries()), 1)
            self.assertIn("function 41", w.act("search", dict(query="function 41")))
            self.assertIn("Tool error", w.act("read", dict(path="../outside")))
            self.assertIn("Tool error", w.act("edit", dict(path=DOCTOR)))

    def test_full_arms_with_a_fixed_policy(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            experiment(Fixed(), corpus(), ROOT / "m3m", d, 1)
            self.assertEqual(len(list(d.glob("*.json"))), 9)

            def get(arm):
                return json.loads((d / f"00-shared-{arm}.json").read_text())

            self.assertIsNone(get("background")["grade"]["reason_turn"])
            self.assertEqual(get("reference")["grade"]["reason_turn"], 0)
            self.assertEqual(get("actual")["grade"]["reason_turn"], 0)
            self.assertEqual(get("actual")["inherited"][0]["reason"], "Workspace must stay last.")
            self.assertTrue(get("inline")["inline"])
            self.assertFalse(get("inline")["grade"]["direction"])
            self.assertEqual(get("actual")["initial_head"], get("background")["initial_head"])
            summary, masked = analyze(d, 1)
            self.assertEqual(summary["physical"]["n"], 9)
            self.assertEqual(len(masked), 2)
            self.assertEqual(summary["readers"]["actual"]["pairs"]["correct"], 0)
            labels = {k: dict(supported=False, note="No explanation") for k in masked}
            checked, _ = analyze(d, 1, labels)
            standalone = checked["readers"]["reference"]["standalone"]
            self.assertEqual((standalone["correct"], standalone["supported_correct"]), (1, 0))
            self.assertRaises(ValueError, analyze, d, 1, {})

    def test_replay_carries_no_extra_physical_cost(self):
        class NoWrite(Fixed):
            def complete(self, state, messages, tools, seed, limit):
                answer = "BLOCK" if "collect_with" in messages[1]["content"] else "PASS"
                return answer, dict(generated=2, prefill=10, finish="stop")

        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            experiment(NoWrite(), corpus(), ROOT / "m3m", d, 1)
            summary, _ = analyze(d, 1)
            self.assertEqual(summary["physical"]["n"], 7)
            self.assertEqual(summary["writers"]["captured"], 0)
            self.assertEqual(summary["readers"]["actual"]["pairs"]["correct"], 1)
            path = d / "00-standalone-actual.json"
            row = json.loads(path.read_text())
            row["seconds"] += 1
            path.write_text(json.dumps(row))
            self.assertRaises(AssertionError, analyze, d, 1)

    def test_grade_requires_a_decision(self):
        row = dict(actions=[], answer="This might be BLOCK")
        self.assertEqual(score(row, "shared", [])["decision"], "missing")
        row["answer"] = "**BLOCK** Shared checks change."
        self.assertTrue(score(row, "shared", [])["direction"])
        self.assertFalse(score(row, "standalone", [])["direction"])
