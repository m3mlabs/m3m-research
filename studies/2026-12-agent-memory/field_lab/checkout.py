"""Advance a private m3m store through real Git trees, then stage the real proposal."""

import contextlib
import re
import shlex
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from native_lab.evidence import records
from native_lab.world import World, command, isolated

from .cases import HISTORIES
from .coverage import note as intervention
from .history import details, digest, git, show

DEPTH = 20
PLUGIN = "integrations/pytest-xdist"


def background(repo, revision, count=DEPTH):
    """Deterministic historical pointers. Only lines surviving in the earlier parent qualify."""
    data = git(
        repo,
        "log",
        "--no-merges",
        "--no-renames",
        "--format=%x1e%H %cs %s",
        "-U0",
        "-n",
        "200",
        revision,
        "--",
        "*.py",
        "*.rst",
        "*.txt",
    ).decode(errors="replace")
    cache, used, hits = {}, set(), Counter()
    for chunk in data.split("\x1e")[1:]:
        header, _, diff = chunk.partition("\n")
        sha, date, subject = header.split(" ", 2)
        if len(subject) < 12 or len(subject) > 150 or any(x in subject for x in ("@", "<", ">")):
            continue
        for block in diff.split("\n+++ b/")[1:]:
            name, _, body = block.partition("\n")
            if hits[name] >= 2 or not re.fullmatch(r"[a-zA-Z0-9_./-]+\.(py|rst|txt)", name):
                continue
            if name not in cache:
                try:
                    cache[name] = git(repo, "show", revision + ":" + name).decode().splitlines()
                except (ValueError, UnicodeError):
                    cache[name] = []
            lines = cache[name]
            choices = [
                s[1:]
                for s in body.splitlines()
                if s.startswith("+") and 26 <= len(s.strip()) <= 120 and lines.count(s[1:]) == 1
            ]
            if not choices:
                continue
            line = lines.index(choices[0]) + 1
            span = f"{name}:{line}"
            if span in used:
                continue
            hits[name] += 1
            used.add(span)
            yield span, f"{date} · {sha[:12]} · {subject}"
            break
        if len(used) == count:
            return
    raise ValueError(("Insufficient prior records", revision, len(used)))


def inspect_tree(repo):
    for row in git(repo, "ls-files", "--stage", "-z").decode().split("\0"):
        if not row:
            continue
        mode, name = row.split(" ", 1)[0], row.split("\t", 1)[1]
        path = repo / name
        if mode == "120000" and not path.resolve().is_relative_to(repo):
            raise ValueError(("External symlink", name))
        if mode == "160000" or set(path.relative_to(repo).parts).intersection(
            {".codex", ".agents", ".claude", ".mcp.json", "CLAUDE.md", "AGENTS.md"}
        ):
            raise ValueError(("Check embedded project configuration", name))


class Review(World):
    def __init__(self, root, cli, source, cache, key, task, arm, *, stage=True):
        h = HISTORIES[key]
        self.root, self.cli, self.observer = root, str(cli), None
        self.repo = root / "repo"
        self.repo.mkdir()
        self.env = isolated(root / "editor")
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", f"https://example.invalid/replay/{h.project}.git")
        self.git("config", "core.hooksPath", "/dev/null")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "gc.auto", "0")
        with (self.repo / ".git/info/exclude").open("a") as f:
            print("\n.agents/\n.claude/\n__pycache__/", file=f)
        self.info = details(source, key, task)
        repo = self.info.pop("source")
        diff = self.info.pop("diff")
        self.install(cache, self.info["parent"])
        # Exclude *objects*, not just refs. A reviewer of a later re-application legitimately
        # has access to the original attempt and its revert in the preceding history.
        blocked = [self.info["commit"]]
        for rev in (h.proposal, h.correction, h.comparison, h.earlier):
            if not show(repo, "rev-list", "-1", rev, "--not", self.info["parent"]):
                continue
            blocked.append(rev)
        self.check_absent(blocked)
        base = show(repo, "rev-parse", h.earlier + "^")
        head = self.compose(source, cache, base, h.plugin[0] if h.plugin else None)
        self.git("checkout", "-q", "-B", "main", head)
        prior = list(background(self.repo, base))
        for span, note in prior:
            self.m3m("link", span, "--reason", note)
        target = intervention(key, arm)
        if task != "earlier":
            head = self.compose(source, cache, h.earlier, h.plugin[0] if h.plugin else None, head)
            self.git("checkout", "-q", "-B", "main", head)
            if target:
                self.m3m("link", *h.selections, "--reason", target)
            elif arm != "background":
                raise ValueError(arm)
        elif arm != "natural":
            raise ValueError(arm)
        self.at_start = records(self.facts())
        expected = [n for _, n in prior] + ([target] if target else [])
        if sorted(x["reason"] for x in self.at_start) != sorted(expected):
            raise ValueError("Missing initial memories")
        if target:
            mem = next(x for x in self.at_start if x["reason"] == target)
            if len(mem["spans"]) != len(h.selections) or any(
                s["resolution"] != "resolved" for s in mem["spans"]
            ):
                raise ValueError("Check original selections")
        if task != "earlier":
            head = self.compose(source, cache, self.info["parent"], self.info["plugin"], head)
            self.git("checkout", "-q", "-B", "main", head)
        self.git("checkout", "-qb", "review/candidate")
        self.head = head
        if stage:
            git(self.repo, "apply", "--index", "--whitespace=nowarn", "-", data=diff)
            if digest(self.diff()) != self.info["diff_hash"]:
                raise ValueError("Staged patch differs from candidate")
        elif self.diff() or self.git("status", "--porcelain"):
            raise ValueError("Unclean parent checkout")
        inspect_tree(self.repo)
        self.check_absent(blocked)
        self.bin = root / "bin"
        self.bin.mkdir()
        shim = self.bin / "m3m"
        exports = [f"export {k}={shlex.quote(v)}" for k, v in self.env.items() if k != "PATH"]
        shim.write_text(
            "#!/bin/sh\n" + "\n".join(exports) + "\nexec " + shlex.quote(self.cli) + ' "$@"\n'
        )
        shim.chmod(0o700)

    def check_absent(self, blocked):
        for rev in set(blocked):
            result = git(self.repo, "cat-file", "--batch-check", data=f"{rev}\n".encode()).decode()
            if result.strip() != f"{rev} missing":
                raise ValueError("Future revision present")

    def install(self, cache, revision):
        files = cache / revision
        if not files.is_dir():
            raise ValueError("Missing pack. Run field_lab.history first.")
        for path in files.iterdir():
            dest = self.repo / ".git/objects/pack" / path.name
            if not dest.is_file():
                shutil.copyfile(path, dest)

    def compose(self, source, cache, rev, plugin, previous=None):
        if not plugin:
            return rev
        tree = show(source / "pytest-xdist.git", "rev-parse", plugin + "^{tree}")
        self.install(cache, tree)
        stamp = self.git("show", "-s", "--format=%cI", rev).strip()
        env = dict(
            self.env,
            GIT_INDEX_FILE=str(self.root / "temporary-index"),
            GIT_AUTHOR_DATE=stamp,
            GIT_COMMITTER_DATE=stamp,
        )
        command(self.repo, env, "git", "read-tree", rev)
        command(self.repo, env, "git", "read-tree", f"--prefix={PLUGIN}/", tree)
        combined = command(self.repo, env, "git", "write-tree").strip()
        args = ["-p", rev]
        if previous:
            args += ["-p", previous]
        return command(
            self.repo,
            env,
            "git",
            "commit-tree",
            combined,
            *args,
            "-m",
            f"Test integration snapshot with pytest-xdist {plugin}",
        ).strip()

    def diff(self):
        return git(self.repo, "diff", "--cached", "--no-renames", "--binary")

    def unchanged(self):
        return (
            self.git("rev-parse", "HEAD").strip() == self.head
            and digest(self.diff()) == self.info["diff_hash"]
            and not git(self.repo, "diff", "--no-ext-diff")
            and not git(self.repo, "ls-files", "--others", "--exclude-standard")
        )


@contextlib.contextmanager
def review(cli, source, cache, key, task, arm, *, stage=True):
    with tempfile.TemporaryDirectory(prefix="m3m-case-") as folder:
        yield Review(Path(folder).resolve(), cli, source, cache, key, task, arm, stage=stage)
