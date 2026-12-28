import json
import unittest
from unittest.mock import patch

from replay_lab import julia_handoff as lab


class HandoffTests(unittest.TestCase):
    def test_partial_advice_is_not_full_delivery(self):
        self.assertEqual(lab.which(lab.LATER[:25]), "none")
        self.assertEqual(lab.which(lab.LATER), "revised")
        self.assertEqual(lab.which(lab.EARLY + lab.LATER), "original+revised")

    def test_lookup_follows_the_first_hook(self):
        log = []

        def fake_hook(repo, env, cli, event, **details):
            log.append(event)
            if event == "PostToolUse":
                self.assertEqual(details["tool_response"]["stdout"], "source")
                self.assertEqual(details["tool_input"]["command"], "cat test/hooks.jl")
            return ""

        def lookup(*args):
            log.append(args[-2])
            return dict(sites=[dict(at=dict(resolution="resolved"), raises=[dict(reason=lab.EARLY)])])

        with (
            patch.object(lab, "hook", fake_hook),
            patch.object(lab, "api", lookup),
            patch.object(lab, "command", return_value="source"),
        ):
            result = lab.inspect("repo", {}, "cli", "test/hooks.jl", 183, "read")
        self.assertEqual(log, ["SessionStart", "PostToolUse", "lookup"])
        self.assertEqual(
            result, dict(start="none", hook="none", lookup="original", resolution=["resolved"])
        )

    def test_session_start_and_tool_output_formats(self):
        with patch.object(lab.subprocess, "run") as run:
            run.return_value.stdout = "guidance"
            self.assertEqual(lab.hook("repo", {}, "cli", "SessionStart"), "guidance")
            run.return_value.stdout = json.dumps({"hookSpecificOutput": {"additionalContext": lab.LATER}})
            self.assertEqual(lab.hook("repo", {}, "cli", "PostToolUse"), lab.LATER)
