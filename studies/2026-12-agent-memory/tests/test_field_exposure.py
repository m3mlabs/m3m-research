import unittest

from field_lab.archive import expected, public
from field_lab.cases import HISTORIES
from field_lab.exposure import progress
from field_lab.guard import PATH, variant


def call(action, hook="", batch=1, tool="Bash", result=""):
    return dict(
        action=action, hook=hook, batch=batch, tool=tool, result=result, error=None, truncated=False
    )


class CoverageTests(unittest.TestCase):
    def test_first_edit_and_a_search_trigger(self):
        body = HISTORIES["skip"].reason
        edit = call("*** Update File: src/_pytest/unittest.py", tool="apply_patch")
        read = call("rg nose src", body)
        row = dict(key="skip", arm="reason", tools=[read, edit], opening=[], denials=[])
        self.assertEqual(progress(row)["before_edit"], "same batch")
        edit["batch"] = 2
        self.assertEqual(progress(row)["before_edit"], "before")
        self.assertTrue(progress(row)["on_search"])
        row["tools"] = [edit, read]
        self.assertEqual(progress(row)["before_edit"], "at edit or later")
        row["tools"] = [edit]
        self.assertEqual(progress(row)["before_edit"], "unobserved")

    def test_explicit_without_source_search(self):
        request = call("m3m status", result=HISTORIES["worker"].reason, batch=None)
        edit = call('{"file_path": "src/_pytest/runner.py"}', tool="Edit", batch=None)
        row = dict(key="worker", arm="reason", tools=[request, edit], opening=[], denials=[])
        info = progress(row)
        self.assertEqual(
            (info["before_edit"], info["prior_searches"], info["first_edit"]), ("before", 0, 2)
        )
        self.assertFalse(info["on_search"])
        row["tools"] = [request]
        self.assertEqual(progress(row)["before_edit"], "no source edit")

    def test_guard_changes_one_boolean(self):
        original = {
            PATH: "head\n    if item.session._teardown_on_stop and (\n        x\n    ):\n        f()\n",
            "test": "unchanged",
        }
        edited = variant(original, "always")
        self.assertEqual(edited[PATH], original[PATH].replace("item.session._teardown_on_stop", "True"))
        self.assertEqual(edited["test"], original["test"])
        with self.assertRaises(ValueError):
            variant(edited, "never")

    def test_remove_identities_without_removing_decorators(self):
        self.assertEqual(public("a@foo.example\n@pytest.fixture"), "<email>\n@pytest.fixture")
        self.assertEqual(public("/private/tmp/decision-study.1234/name"), "<study>/name")
        self.assertEqual(public("pytest-of-alice/project"), "pytest-of-user/project")

    def test_preserve_every_planned_assignment(self):
        self.assertEqual(len(set(expected())), 32 + 8 + 24 + 12 + 15)
