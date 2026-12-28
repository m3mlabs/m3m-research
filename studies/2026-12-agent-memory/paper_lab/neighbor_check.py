"""A two-revision control for historical lookup and confirmation in an isolated profile."""

import argparse
import tempfile
from pathlib import Path

from native_lab.world import command, isolated
from review.move_sample import BINARY

from .collect import sha
from .neighborhood import dated, point, retrieve, save
from .packets import tag
from .projected_review import Workspace


def check(cli):
    assert sha(cli) == BINARY
    with tempfile.TemporaryDirectory(prefix="research-address-test-") as tmp:
        root = Path(tmp).resolve()
        repo = root / "small"
        repo.mkdir()
        env = isolated(root / "fixture")

        def git(*args):
            return command(repo, env, "git", *args).strip()

        def revision(n):
            (repo / "ticket.py").write_text("def ticket(t):\n    return t >= " + str(n) + "\n")
            git("add", "ticket.py")
            git("commit", "-qm", "Revise cutoff")
            return git("rev-parse", "HEAD")

        git("init", "-q", "--template=", "--initial-branch=main")
        git("config", "core.hooksPath", "/dev/null")
        first = revision(18)
        cell = dict(
            p=2,
            why="ok",
            oid=git("rev-parse", first + ":ticket.py"),
            text=tag((repo / "ticket.py").read_text()),
        )
        row = dict(task=dict(i=1, rev=first), spans=[[2, 2, 2]], source=[cell], fallback=[])
        second = revision(21)
        w = Workspace(root, repo)
        point(w, first)
        known = {}

        def lookup(head):
            return retrieve(w, cli, "ticket.py", cell, head, known)["sites"]

        assert not lookup(first)
        assert save(w, cli, "control", row, {2: "ticket.py"}, known)["steps"] == ["confirmed"]
        assert lookup(first) == [[[1, 0, 0]]]
        point(w, second)
        # The unresolved endpoint is still in the list and can have drifted=false.
        assert lookup(second) == [[[1, 0, 1]]]
        assert lookup(first) == [[[1, 0, 0]]]
        git("mv", "ticket.py", "price.py")
        (repo / "price.py").write_text("def ticket(t):\n    return t >= 18\n")
        git("add", "price.py")
        git("commit", "-qm", "Move original policy")
        third = git("rev-parse", "HEAD")
        point(w, third)
        assert not retrieve(w, cli, "price.py", cell, third, known)["sites"]
        tree = dated(w, third)
        assert tree == git("rev-parse", "HEAD^{tree}")
        assert retrieve(w, cli, "price.py", cell, third, known)["sites"] == [[[1, 0, 1]]]
        assert lookup(first) == [[[1, 0, 0]]]
        print("Verified registration, historical lookup and discovery of a newly named file")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cli", type=Path, required=True)
    check(p.parse_args().cli.resolve())
