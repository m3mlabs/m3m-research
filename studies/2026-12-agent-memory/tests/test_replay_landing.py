import tempfile
import unittest
from pathlib import Path

from field_lab.history import git, show
from replay_lab.landing import entries, history, locate, reconstruct


class LandingTests(unittest.TestCase):
    def setUp(self):
        here = tempfile.TemporaryDirectory()
        self.addCleanup(here.cleanup)
        self.work = Path(here.name)
        git(self.work, "init", "--quiet", "--template=")
        self.repo = self.work / ".git"
        (self.work / "code file").write_text("old\n")
        self.start = self.commit("start")
        self.row = dict(base=self.start, created=0)
        (self.work / "tests").write_text("expected\n")
        (self.work / "code file").write_text("fixed\n")
        git(self.work, "add", "--all")
        self.args = [
            git(self.work, "diff", "--cached", self.start, "--", k).decode()
            for k in ("tests", "code file")
        ]
        self.fix = self.commit("fix")

    def commit(self, title):
        git(self.work, "add", "--all")
        git(
            self.work,
            "-c",
            "user.name=Example",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-q",
            "-m",
            title,
        )
        return show(self.work, "rev-parse", "HEAD")

    def test_disposable_index_and_clock(self):
        graph = history(self.repo, self.fix)
        before = {p for p in self.repo.rglob("*") if p.is_file()}
        snapshot = (self.repo / "index").read_bytes()
        r = locate(self.repo, graph, self.row, self.args)
        self.assertEqual(r["landing"], self.fix)
        self.assertEqual(r["paths"], ["code file"])
        self.assertEqual(r["test_paths"], ["tests"])
        self.assertEqual(r["other_files"], 0)
        self.assertEqual((self.repo / "index").read_bytes(), snapshot)
        self.assertEqual({p for p in self.repo.rglob("*") if p.is_file()}, before)
        self.assertEqual(
            locate(self.repo, graph, dict(self.row, created=r["landed"]), self.args)["status"],
            "clock_conflict",
        )
        self.assertEqual(
            locate(self.repo, graph, dict(self.row, base="3" * 40), self.args)["status"],
            "off_first_parent",
        )
        with self.assertRaises(ValueError):
            reconstruct(self.repo, "HEAD", *self.args)

    def test_partial_match_and_repeated_landing(self):
        graph = history(self.repo, self.fix)
        graph[1][0] -= 1
        self.assertEqual(locate(self.repo, graph, self.row, self.args)["status"], "verified")
        self.assertEqual(
            locate(self.repo, graph, self.row, [self.args[0].replace("expected", "other"), self.args[1]])[
                "status"
            ],
            "no_landing",
        )
        self.assertEqual(
            locate(self.repo, graph, self.row, ["", self.args[1]])["status"], "test_patch_failed"
        )
        self.assertEqual(
            locate(self.repo, graph, self.row, [self.args[0], self.args[1].replace("-old", "-bad")])[
                "status"
            ],
            "fix_patch_failed",
        )
        git(self.work, "revert", "--no-commit", self.fix)
        self.commit("reverse")
        git(self.work, "cherry-pick", "--no-commit", self.fix)
        repeated = self.commit("again")
        self.assertEqual(
            locate(self.repo, history(self.repo, repeated), self.row, self.args)["status"], "ambiguous"
        )

    def test_header_not_confused_with_path(self):
        path = "a" * 40 + "\t1234"
        raw = b":100644 100644 " + b"a" * 40 + b" " + b"b" * 40 + b" M"
        self.assertEqual(list(entries(raw + b"\0" + path.encode() + b"\0")), [(path, raw)])
        with self.assertRaises(ValueError):
            list(entries(b"unexpected"))
