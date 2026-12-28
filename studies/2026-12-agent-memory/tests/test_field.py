"""Invariant checks for the historical comparison. No client or remote service needed."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from field_lab.assess import annotated, check, keycode, packet, timing
from field_lab.cases import HISTORIES, prompt, schedule
from field_lab.checkout import DEPTH, Review, background
from field_lab.history import pack
from native_lab.clients import MODELS
from native_lab.world import isolated


def fake(name="worker", task="proposal", arm="reason"):
    model = "sol"
    h = HISTORIES[name]
    initial = [dict(reason=f"earlier change {i}") for i in range(DEPTH)]
    if arm == "reason":
        initial.append(dict(reason=h.reason))
    return dict(
        key=name,
        arm=arm,
        phase="reader",
        model=model,
        requested=MODELS[model],
        order=1 + schedule(model).index((name, task, arm)),
        task=task,
        repeat=0,
        prompt=prompt(name),
        snapshot=dict(commit=getattr(h, task), earlier=h.earlier),
        unchanged=True,
        warnings=[],
        overage=None,
        tools=[event("rg rule -n")],
        opening=[],
        denials=[],
        answer="Example",
        initial=initial,
        input=100,
        output=14,
        cache_read=14,
        cache_write=0,
    )


def event(command, result="", hook="", batch=None):
    return dict(
        action=command, result=result, hook=hook, batch=batch, tool="Bash", error=None, truncated=False
    )


class ProtocolTests(unittest.TestCase):
    def test_every_cell_once_per_repeat(self):
        for repeat in [0, 1]:
            a = schedule("sonnet", "reader", repeat)
            b = schedule("sol", "reader", repeat)
            self.assertEqual(set(a), set(b))
            self.assertEqual(len(set(a)), 16)
            self.assertEqual(len(set(a[:8]) & set(b[:8])), 0)
            self.assertEqual(len(set(a[:8]) & set(a[8:])), 0)
            self.assertTrue(
                all(t == "earlier" and arm == "natural" for _, t, arm in schedule("sol", "writer"))
            )
            for k, h in HISTORIES.items():
                self.assertNotIn(h.reason, prompt(k))
                self.assertNotIn(h.proposal, prompt(k))
                self.assertTrue(
                    all(
                        len(x) == 40
                        for x in [h.earlier, h.proposal, h.comparison, h.correction, *h.plugin]
                    )
                )

    def test_session_start_without_warnings_and_ordinary_search(self):
        row = fake()
        check(row)
        self.assertEqual(timing(row)["arrival"], "unobserved")
        row["tools"][0]["hook"] = "some other text"
        self.assertEqual(timing(row)["arrival"], "unobserved")
        row["tools"][0]["hook"] = HISTORIES["worker"].reason
        self.assertEqual(timing(row)["arrival"], "hook")
        self.assertEqual(timing(row)["search"], 1)

    def test_explicit_only_mixed_and_simultaneous(self):
        row = fake()
        target = HISTORIES["worker"].reason
        row["tools"] = [
            event("m3m lookup main.py", target, batch=1),
            event("rg -n foo", "lines", "unrelated", batch=1),
        ]
        self.assertEqual(timing(row)["arrival"], "lookup")
        row["tools"][1]["hook"] = target
        self.assertEqual(timing(row)["arrival"], "together")
        row["tools"][1]["batch"] = 2
        self.assertEqual(timing(row)["arrival"], "lookup first")
        row["tools"].reverse()
        self.assertEqual(timing(row)["arrival"], "hook first")

    def test_bad_control_and_wrong_patch(self):
        row = fake(arm="background")
        check(row)
        row["tools"][0]["hook"] = HISTORIES["worker"].reason
        with self.assertRaisesRegex(ValueError, "Unexpected reason"):
            check(row)
        row["snapshot"]["commit"] = HISTORIES["worker"].correction
        with self.assertRaisesRegex(ValueError, "candidate"):
            check(row)

    def test_mask_and_wrong_grade(self):
        row = fake()
        (entry,) = packet([row])
        self.assertEqual(set(entry), {"answer", "case", "id", "task"})
        wrong = dict(id=keycode(row), decision="hold", finding="clear", basis="test")
        with self.assertRaisesRegex(ValueError, "finding"):
            annotated(row, wrong)
        row["answer"] = "Changed after grading"
        with self.assertRaisesRegex(ValueError, "different answer"):
            annotated(row, wrong)


class ArchiveTests(unittest.TestCase):
    def test_peers_have_no_objects_from_future_commits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / "src"
            source.mkdir()
            env = isolated(root / "state")

            def run(*args):
                return subprocess.check_output(["git", *args], cwd=source, env=env, text=True).strip()

            run("init", "-q", "-b", "main")
            file = source / "source.py"
            past = "a_unique_variable_in_earlier_work = 42"
            file.write_text(past + "\n")
            run("add", ".")
            run("commit", "-qm", "Record the earlier choice")
            first = run("rev-parse", "HEAD")
            file.write_text("a_future_answer_that_only_the_grader_knows = 9\n")
            run("commit", "-qam", "Replace the earlier code")
            later = run("rev-parse", "HEAD")
            cache = root / "cache"
            cache.mkdir()
            pack(source, cache, first)
            r = Review.__new__(Review)
            r.repo = root / "review"
            r.repo.mkdir()
            r.env = env
            r.git("init", "-q", "-b", "main")
            r.install(cache, first)
            r.git("checkout", "-q", "-B", "main", first)
            r.check_absent([later])
            self.assertEqual(r.git("show", "HEAD:source.py").strip(), past)
            (record,) = background(r.repo, first, 1)
            self.assertEqual(record[0], "source.py:1")
            self.assertIn(first[:12], record[1])
            with self.assertRaisesRegex(ValueError, "Future revision"):
                r.check_absent([first])
