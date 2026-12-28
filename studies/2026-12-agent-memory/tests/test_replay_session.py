import json
import tempfile
import unittest
from pathlib import Path

from field_lab.history import digest, git, show
from replay_lab.audit import mentions, partition
from replay_lab.session import archive, at_assignment, checkout
from replay_lab.trajectories import project


def text(body, when=2, kind="pr"):
    return dict(
        body=body, at=when, url="https://example.invalid/text", sha=digest(body.encode()), kind=kind
    )


class SessionTests(unittest.TestCase):
    def test_only_past_versions(self):
        early = dict(
            repo="p", canonical="p", id="early", landing="a" * 40, pr="first", end=1, available=2
        )
        target = dict(
            repo="p",
            canonical="p",
            id="target",
            landing="b" * 40,
            pr="second",
            start=1,
            end=3,
            created=6,
            available=7,
            base_time=4,
            issue="https://example.invalid/text",
            request_status="dated",
            body=digest(b"task"),
            title_hash=digest(b"title"),
        )
        events = dict(
            early=[text("earlier"), text("updated later", 5)],
            target=[
                dict(text("task", kind="issue"), title="title"),
                text("extra", 4, "issue_comment"),
                text("solution", 6),
                text("future", 8),
            ],
        )
        files, prior = archive([target, early], events, target)
        self.assertEqual(prior, [early])
        self.assertEqual(len(files), 3)
        joined = str(files)
        self.assertIn("earlier", joined)
        self.assertIn("title", joined)
        self.assertIn("extra", joined)
        for word in ("future", "solution", "updated later"):
            self.assertNotIn(word, joined)
        events["early"].append(text("after opening", 6))
        later, prior = archive([target, early], events, at_assignment(target))
        self.assertIn("updated later", str(later))
        self.assertNotIn("after opening", str(later))
        self.assertNotIn("solution", str(later))
        self.assertEqual(prior, [early])
        integrated = dict(early, available=5)
        self.assertEqual(archive([target, integrated], events, target)[1], [])
        self.assertEqual(archive([target, integrated], events, at_assignment(target))[1], [integrated])
        for unavailable in [dict(integrated, end=2), dict(integrated, available=6)]:
            self.assertEqual(archive([target, unavailable], events, at_assignment(target))[1], [])
        with self.assertRaises(ValueError):
            at_assignment(dict(target, base_time=7))
        review, _ = archive([target, early], events, target, True)
        self.assertIn("updated later", str(review))
        self.assertIn("solution", str(review))
        self.assertNotIn("future", str(review))
        with self.assertRaises(ValueError):
            archive([target], events, dict(target, request_status="ambiguous_issue"))
        events["target"][0]["body"] = "mutated text"
        with self.assertRaises(ValueError):
            archive([target], events, target)

    def test_earlier_checkout_has_no_future_object(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            src = p / "source"
            src.mkdir()
            git(src, "init", "-q", "--template=")

            def commit(value):
                (src / "file").write_text(value)
                git(src, "add", "file")
                git(
                    src,
                    "-c",
                    "user.name=Unit",
                    "-c",
                    "user.email=unit@example.invalid",
                    "commit",
                    "-qm",
                    value,
                )
                return show(src, "rev-parse", "HEAD")

            start = commit("before")
            after = commit("answer")
            other = p / "dest"
            self.assertEqual(checkout(src / ".git", other, start), 3)
            self.assertEqual((other / "file").read_text(), "before")
            self.assertEqual(show(other, "remote"), "")
            self.assertFalse((other / ".git/objects/info/alternates").exists())
            with self.assertRaises(ValueError):
                git(other, "cat-file", "-e", after)

    def test_published_receipt_never_exposes_messages(self):
        row = dict(problem_statement="a task", patch="diff --git a/a b/a", test_patch="hidden")
        transcript = dict(
            messages=[
                dict(role="user", content="a task"),
                dict(role="tool", content="private"),
                dict(role="exit", extra=dict(exit_status="Submitted", submission=row["patch"])),
            ]
        )
        r = project(json.dumps(transcript).encode(), row)
        self.assertTrue(r["identical"] and r["prompt_found"])
        self.assertFalse(r["possible_label"])
        self.assertNotIn("private", str(r))
        self.assertNotIn("diff --git", str(r))

    def test_same_repository_references_and_partition(self):
        self.assertEqual(mentions("org/x#10 #7 https://github.com/Team/P/pull/23", "team/p"), {7, 23})
        self.assertEqual(partition(dict(repo="pallets/click")), "development")
        self.assertEqual(
            partition(dict(repo="a", canonical="renamed")), partition(dict(repo="b", canonical="renamed"))
        )
