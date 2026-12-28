"""Expose a whitelist of Git blobs in a disposable, otherwise empty worktree."""

import hashlib
import re
import subprocess
import tempfile
from functools import partial
from pathlib import Path

from field_lab.history import git
from native_lab.world import isolated

from .change_review import review
from .citation_review import invoke, register
from .collect import write
from .projected import MAX_BLOB, admit, key, material
from .score import get


def blobid(body):
    return hashlib.sha1(b"blob %d\0" % len(body) + body).hexdigest()


def bytes_for(mirror, ids):
    ids = sorted(set(ids))
    if ids:
        assert all(re.fullmatch("[a-f0-9]{40}", h) for h in ids)
        raw = git(mirror, "cat-file", "--batch", data=("\n".join(ids) + "\n").encode())
        point = 0
        for h in ids:
            boundary = raw.index(b"\n", point)
            oid, kind, size = raw[point:boundary].split()
            assert oid.decode() == h and kind == b"blob" and 0 <= int(size) <= MAX_BLOB
            last = boundary + 1 + int(size)
            body = raw[boundary + 1 : last]
            assert blobid(body) == h and raw[last : last + 1] == b"\n"
            yield h, body
            point = last + 1
        assert point == len(raw)


class Workspace:
    def __init__(self, root, mirror):
        self.home = isolated(root / "profile")
        self.home.update(GIT_NO_REPLACE_OBJECTS="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0")
        self.mirror = mirror
        self.repo = root / "projection"
        self.repo.mkdir()
        self.objects = {}
        self.known = {}
        self.pos = -1
        self.names = set()
        self.command("init", "-q", "--template=", "--initial-branch=main")
        for k, v in (
            ("core.hooksPath", "/dev/null"),
            ("core.autocrlf", "false"),
            ("core.filemode", "false"),
            ("core.fsmonitor", "false"),
            ("gc.auto", "0"),
            ("maintenance.auto", "false"),
            ("remote.origin.url", "https://example.invalid/public/work.git"),
        ):
            self.command("config", k, v)
        source = Path(
            git(mirror, "rev-parse", "--path-format=absolute", "--git-path", "objects")
            .decode()
            .strip()
        ).resolve()
        assert source.is_dir() and "\n" not in str(source)
        adjunct = self.repo / ".git/objects/info/alternates"
        assert not adjunct.exists()
        adjunct.write_text(str(source) + "\n")

    def command(self, *args, data=None):
        child = subprocess.run(
            ["git", *args],
            input=data,
            cwd=self.repo,
            env=self.home,
            timeout=120,
            capture_output=True,
        )
        if child.returncode:
            raise RuntimeError((args[:2], child.stderr[:340]))
        return child.stdout

    def place(self, chosen):
        assert admit(chosen)
        changes = {p: h for p, h in chosen.items() if self.objects.get(p) != h}
        remove = {p for p, h in self.objects.items() if chosen.get(p) != h}
        incoming = dict(bytes_for(self.mirror, changes.values()))
        for rel in sorted(remove):
            path = self.repo / rel
            assert path.resolve() == path and blobid(path.read_bytes()) == self.objects[rel]
            path.unlink()
            parent = path.parent
            while parent != self.repo and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent
        for rel, h in sorted(changes.items()):
            path = self.repo / rel
            assert path.resolve() == path and path.is_relative_to(self.repo)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(incoming[h])
            assert blobid(path.read_bytes()) == h and not path.is_symlink()
        self.objects = dict(chosen)

    def visit(self, row):
        assert row["tree"] == "checked" and row["pos"] >= self.pos
        if row["pos"] == self.pos:
            return
        head = row["head"]
        status, selected, n = material(self.mirror, head, self.names, self.known)
        assert (
            status == "checked"
            and row["signature"] == key(selected)
            and n == row["projected_bytes"]
        )
        assert len(self.names) == row["eligible"] and len(selected) == row["present"]
        self.place(selected)
        self.command("update-ref", "refs/heads/main", head)
        assert self.command("rev-parse", "HEAD").strip().decode() == head
        if row["parent"]:
            assert self.command("rev-parse", "HEAD^1").strip().decode() == row["parent"]
        # read-tree must never be asked to update the worktree. Even skipped
        # index entries have their actual modes and OIDs from this revision.
        self.command("read-tree", "--empty")
        self.command("read-tree", head)
        entries = self.command("ls-files", "--cached", "-z").split(b"\0")
        assert entries.pop() == b""
        included = {p.encode() for p in selected}
        assert included <= set(entries)
        skipped = b"".join(name + b"\x00" for name in entries if name not in included)
        if skipped:
            self.command("update-index", "--skip-worktree", "-z", "--stdin", data=skipped)
        index = self.command("ls-files", "-t", "-z").split(b"\0")
        assert index.pop() == b""
        assert {s[2:] for s in index if s[:2] != b"S "} == included
        self.pos = row["pos"]


def replay(folder, mirror, cal, inventory, cli):
    name = cal["project"]
    call = partial(invoke, cli)
    items = folder / "items"
    items.mkdir(exist_ok=True)
    output = []
    saved = {}
    with tempfile.TemporaryDirectory(prefix="memory-projection-") as d:
        workspace = Workspace(Path(d).resolve(), mirror)
        repo, env = workspace.repo, workspace.home
        pending = {}
        records = inventory["rows"]
        for n, row in enumerate(records):
            i = row["pos"]
            eligible = row["tree"] == "checked"
            current = dict(pos=i, available=len(saved))
            if eligible:
                workspace.names.update(p for p, *_ in row.get("spans", []))
                workspace.visit(row)
            if row["read"]:
                assert n > 0 and records[n - 1]["pos"] == i - 1
                if eligible and records[n - 1]["tree"] == "checked":
                    current["pending"] = pending.pop(i)
                    active = review(repo, env, row["parent"], "confirmed", saved, call=call)
                    current["alerts"] = [dict(pos=key, **v) for key, v in sorted(active.items())]
            if row.get("spans"):
                assert eligible and row["write"]
                reason, entry = register(name, mirror, repo, env, row, cli)
                current["entry"] = entry
                if entry["written"]:
                    assert reason not in saved
                    saved[reason] = i
            if n + 1 < len(records):
                nxt = records[n + 1]
                if eligible and nxt["read"] and nxt["tree"] == "checked":
                    assert nxt["pos"] == i + 1 and nxt["parent"] == row["head"]
                    check = call(repo, env, "drift", "--all", "--max-rows", "all")
                    pending[i + 1] = sorted(
                        {saved[r["reason"]] for g in check["groups"] for r in g["raises"]}
                    )
            if row["read"] or row["write"]:
                path = items / (row["head"] + ".json")
                if path.exists():
                    assert get(path) == current
                else:
                    write(path, current)
                output.append(current)
                if len(output) % 50 == 0:
                    print(name, n + 1, "of", len(records), "registered", len(saved), flush=True)
        assert not pending
        for rel, h in workspace.objects.items():
            assert blobid((repo / rel).read_bytes()) == h
    return dict(project=name, rows=output)
