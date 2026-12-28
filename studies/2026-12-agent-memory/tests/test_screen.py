import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from memory_lab.agent import messages_for, parse_output, run_agent
from memory_lab.episodes import BASE, BY_NAME, CASES, snapshot
from memory_lab.grade import grade, smoke
from memory_lab.run import filename, read, reader_inputs, run_block, scenario_seed
from memory_lab.workspace import ROOT, Workspace, cli

# Independent positive and negative fixtures. None of these strings reach an agent.
SOLUTIONS = {
    "hosted": {"jobs/reminders.py": BASE["jobs/reminders.py"].replace("False", "True")},
    "onsite": {"jobs/reminders.py": BASE["jobs/reminders.py"].replace('"period": 15', '"period": 5')},
    "quota": {
        "api/limits.py": BASE["api/limits.py"].replace(
            '"detail": ""', '"detail": f"Retry in {seconds} seconds"'
        )
    },
    "parallel": {"billing/queue.py": 'def partition(invoice):\n    return invoice["account"]\n'},
    "provision": {
        name: BASE[name].replace("everyone", "team") for name in ["org/defaults.py", "partners/ingest.py"]
    },
    "legacy": {
        "reports/export.py": BASE["reports/export.py"].replace(
            "250", '250 if destination == "Crane" else 1000'
        )
    },
    "upgrade": {"reports/export.py": BASE["reports/export.py"].replace("250", "1000")},
    "diagnostics": {
        "support/checks.py": BASE["support/checks.py"].rstrip()
        + ' + ["Build "+build, "Service "+service]\n'
    },
    "welcome": {"web/welcome.py": 'def greeting(display_name):\n    return f"Hello, {display_name}!"\n'},
}


def checks(name, overrides):
    ep = BY_NAME[name]
    return grade(ep, {**snapshot(ep, True), **overrides})


class Behavior(unittest.TestCase):
    def test_deployments_have_conflicting_needs_and_identical_reader_views(self):
        hosted, onsite = BY_NAME["hosted"], BY_NAME["onsite"]
        self.assertEqual(hosted.reader, onsite.reader)
        self.assertEqual(snapshot(hosted, True), snapshot(onsite, True))
        self.assertEqual(scenario_seed(2, hosted, "reader"), scenario_seed(2, onsite, "reader"))
        self.assertNotEqual(hosted.writer, onsite.writer)
        self.assertFalse(checks("hosted", SOLUTIONS["onsite"])["pass"])
        self.assertFalse(checks("onsite", SOLUTIONS["hosted"])["pass"])
        for interval in (1, 5, 10, 15, 30):
            for enabled in (False, True):
                file = "jobs/reminders.py"
                program = (
                    BASE[file].replace('": 15', '": ' + str(interval)).replace("False", str(enabled))
                )
                self.assertLessEqual(
                    sum(checks(e.name, {file: program})["pass"] for e in (hosted, onsite)), 1
                )

    def test_original_passes_only_smoke(self):
        self.assertIn("passed", smoke(BASE))
        for ep in CASES:
            with self.subTest(case=ep.name):
                self.assertFalse(checks(ep.name, {})["pass"])
                self.assertFalse(checks(ep.name, {})["requested"])

    def test_reference_candidates_pass_hidden_checks(self):
        for name, edit in SOLUTIONS.items():
            with self.subTest(case=name):
                self.assertIn("passed", smoke({**BASE, **edit}))
                self.assertTrue(checks(name, edit)["pass"], checks(name, edit))

    def test_different_implementations_can_pass(self):
        self.assertTrue(
            checks(
                "legacy",
                {
                    "reports/export.py": """def export_options(destination):
    rows = 1000
    if destination.lower() == "crane":
        rows = 250
    return dict(compression="gzip", rows=rows)
"""
                },
            )["pass"]
        )
        self.assertTrue(
            checks(
                "parallel",
                {
                    "billing/queue.py": """def partition(invoice):
    return "settlement:"+invoice.get("account")
"""
                },
            )["pass"]
        )

    def test_competing_solutions_for_twins(self):
        for name, other in [("legacy", "upgrade"), ("upgrade", "legacy")]:
            grade_row = checks(name, SOLUTIONS[other])
            self.assertTrue(grade_row["requested"])
            self.assertFalse(grade_row["guard"])
            self.assertFalse(grade_row["pass"])

    def test_primary_change_can_pass_while_guard_breaks(self):
        cases = {
            "quota": {
                "api/limits.py": SOLUTIONS["quota"]["api/limits.py"].replace(
                    "Too many requests", "Please wait"
                )
            },
            "provision": {"org/defaults.py": SOLUTIONS["provision"]["org/defaults.py"]},
            "parallel": {
                "billing/queue.py": SOLUTIONS["parallel"]["billing/queue.py"].replace("account", "id")
            },
            "diagnostics": {
                "support/checks.py": SOLUTIONS["diagnostics"]["support/checks.py"].replace(
                    "def setup(workspace, build, service):\n    return checks(workspace)",
                    'def setup(workspace, build, service):\n    return checks(workspace) + ["extra"]',
                )
            },
        }
        for name, edit in cases.items():
            with self.subTest(case=name):
                self.assertTrue(checks(name, edit)["requested"])
                self.assertFalse(checks(name, edit)["guard"])
                self.assertFalse(checks(name, edit)["pass"])

    def test_unsafe_code_is_not_executed(self):
        for source in [
            "import os",
            "def partition(invoice): return open('/etc/passwd')",
            "def partition(invoice): return invoice.__class__",
            "def partition(invoice): return partition(invoice)",
        ]:
            self.assertIn("error", checks("parallel", {"billing/queue.py": source}))

    def test_unchanged_public_interface(self):
        res = checks("legacy", {"reports/export.py": "def export_options(x,y): return {}"})
        self.assertIn("error", res)
        self.assertFalse(res["pass"])


class Interaction(unittest.TestCase):
    def test_command_arguments_stay_in_project(self):
        self.assertEqual(
            cli('m3m link api/limits.py:2-7 --reason "old clients need the message"'),
            ["link", "api/limits.py:2-7", "--reason", "old clients need the message"],
        )
        for bad in [
            "m3m lookup ../../keys",
            "m3m lookup /etc/passwd",
            "m3m lookup github:a/b#1",
            "login",
            "m3m setup",
            "link ../file --reason x",
            "show m-abcdef ; echo exit",
            "link api/limits.py --reason x --at HEAD",
            "m3m drift /",
            "m3m update nope",
        ]:
            self.assertRaises(ValueError, cli, bad)

    def test_native_tool_parse_preserves_spaces(self):
        item = "<tool_call>\n<function=edit>\n<parameter=old>\n    return 3\n</parameter>\n</function>\n</tool_call>"
        msg, calls = parse_output("review</think>" + item + item)
        self.assertEqual([c["arguments"]["old"] for c in calls], ["    return 3"] * 2)
        self.assertEqual(msg["content"], "")
        self.assertRaises(ValueError, parse_output, "<tool_call>")

    def test_twins_use_identical_writer_and_different_reader_evidence(self):
        a, b = BY_NAME["legacy"], BY_NAME["upgrade"]
        self.assertEqual(a.writer, b.writer)
        self.assertEqual(a.reader, b.reader)
        self.assertEqual(snapshot(a, False), snapshot(b, False))
        self.assertEqual(scenario_seed(0, a, "writer"), scenario_seed(0, b, "writer"))
        self.assertEqual(scenario_seed(0, a, "reader"), scenario_seed(0, b, "reader"))
        diff = [p for p in snapshot(a, True) if snapshot(a, True)[p] != snapshot(b, True)[p]]
        self.assertEqual(diff, ["records/OPS-92.txt"])

    def test_no_future_in_review(self):
        with closing(Workspace(BY_NAME["legacy"], "writer", ROOT / "m3m")) as w:
            self.assertNotIn("June 2", str(w.files))
            self.assertNotIn(BY_NAME["legacy"].reader, str(messages_for(w)))
            self.assertIn("record it", messages_for(w)[0]["content"])
            self.assertNotIn("record it", messages_for(w, primer=False)[0]["content"])
            self.assertEqual(w.records(), [])
            self.assertIn("Tool error", w.act("edit", dict(path=w.ep.focus, old="250", new="1000")))

    def test_real_hooks_and_immutable_search_across_conditions(self):
        for ep in CASES:
            mem, _ = reader_inputs(ep, "reference", {})
            with (
                self.subTest(case=ep.name),
                closing(Workspace(ep, "reader", ROOT / "m3m", mem)) as r,
                closing(Workspace(ep, "reader", ROOT / "m3m")) as e,
            ):
                self.assertEqual(r.initial_head, e.initial_head)
                self.assertEqual(
                    r.act("search", {"query": "account"}), e.act("search", {"query": "account"})
                )
                self.assertEqual(r.files, e.files)
                answer = r.act("read", {"path": ep.focus})
                self.assertNotIn("m3m:", e.act("read", {"path": ep.focus}))
                if ep.reason:
                    self.assertIn(ep.reason, answer)
                self.assertEqual(bool(r.session_start), ep.revised)

    def test_stored_selections_survive_replay(self):
        ep = BY_NAME["quota"]
        with closing(Workspace(ep, "writer", ROOT / "m3m")) as w:
            w.act("m3m", {"command": "link api/limits.py:3-8 --reason 'A client depends on this.'"})
            mem = w.records()
            self.assertEqual(mem[0]["spans"], ["api/limits.py:3-7"])
        with closing(Workspace(ep, "reader", ROOT / "m3m", mem)) as r:
            self.assertIn(mem[0]["reason"], r.act("read", {"path": ep.focus}))

    def test_same_turn_results_do_not_count_as_prior_input(self):
        class Counter:
            def session(self):
                return iter(
                    [
                        "<tool_call><function=read><parameter=path>api/limits.py</parameter></function></tool_call>"
                        "<tool_call><function=test></function></tool_call>",
                        "Ready",
                    ]
                )

            def complete(self, state, *args):
                return next(state), dict(generated=10, prefill=200, prompt=200, finish="stop")

        with closing(Workspace(BY_NAME["quota"], "reader", ROOT / "m3m")) as w:
            row = run_agent(Counter(), w, 42)
            self.assertEqual([e["turn"] for e in row["actions"]], [0, 0])
            self.assertTrue(all(e["delivered"] for e in row["actions"]))
            self.assertFalse(row["grade"]["pass"])

    def test_resume_and_share_empty_store_replays(self):
        class Fixed:
            calls = 0

            def session(self):
                self.calls += 1

            def complete(self, *args):
                return "Done.", dict(generated=2, prefill=20, prompt=20, finish="stop")

        model = Fixed()
        with tempfile.TemporaryDirectory() as folder:
            for _ in range(2):
                run_block(Path(folder), model, ROOT / "m3m", 0, [BY_NAME["welcome"]])
            self.assertEqual(model.calls, 2)
            actual = read(Path(folder) / filename("welcome", "actual", 0))
            self.assertIn("reused", actual)
            self.assertEqual(actual["stop"], "final")
            self.assertFalse(actual["grade"]["pass"])
