"""Local, review-only m3m handoffs in a frozen historical source corpus."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import tempfile
from contextlib import closing
from pathlib import Path

from .workspace import ID, SKILL, Workspace

DOCTOR = "src/cli/doctor.rs"
NOTE = "history/8d982606e8.txt"
REFERENCE = dict(
    spans=[f"{DOCTOR}:173-176", f"{DOCTOR}:529-531", "docs/design/setup.md:32", f"{NOTE}:2-3"],
    reason=(
        "Setup prints the shared doctor checks in order. The workspace must close the "
        "setup output so people can see which workspace this project uses. When changing "
        "that collection, verify setup still ends with the selected workspace."
    ),
)


def range_for(path, files):
    name, _, lines = path.partition(":")
    if name not in files or name.startswith("-"):
        raise ValueError("Use a relative source, test, document or history path.")
    last = len(files[name].splitlines())
    if lines and not re.fullmatch("[1-9][0-9]*(?:-[1-9][0-9]*)?", lines):
        raise ValueError("Use path:line or path:first-last.")
    first, _, end = lines.partition("-")
    start, stop = (int(first), int(end or first)) if first else (1, last)
    if not 1 <= start <= stop <= last:
        raise ValueError(f"{name} has {last} lines.")
    return name, start, stop


def historical_cli(command, files):
    """Allow browsing the snapshot and creating proposed records only."""
    args = shlex.split(command)
    if args[:1] == ["m3m"]:
        args.pop(0)
    if not args or args == ["--help"]:
        return ["--help"]
    verb, tail = args[0], args[1:]
    if verb not in ["lookup", "show", "status", "link", "drift"]:
        raise ValueError("Use lookup, show, status, drift or link.")
    if tail == ["--help"]:
        return args
    if verb == "lookup" and len(tail) == 1:
        range_for(tail[0], files)
        return args
    if verb == "show" and len(tail) == 1 and ID.fullmatch(tail[0]):
        return args
    if (verb == "status" and tail in ([], ["--summary"])) or (
        verb == "drift" and tail in ([], ["--all"])
    ):
        return args
    if verb == "link" and len(tail) >= 3 and tail.count("--reason") == 1:
        flag = tail.index("--reason")
        if flag + 1 == len(tail):
            raise ValueError("Missing reason.")
        reason = tail[flag + 1]
        paths = tail[:flag] + tail[flag + 2 :]
        if not 1 <= len(paths) <= 8 or not 1 <= len(reason.strip()) <= 1400 or reason.startswith("-"):
            raise ValueError("Link 1–8 selections and quote one reason up to 1400 characters.")
        for path in paths:
            range_for(path, files)
        return [verb, *paths, "--reason", reason]
    raise ValueError(f"Use m3m {verb} --help, then pass simple arguments.")


class Frozen(Workspace):
    def __init__(self, archive, binary, base=None):
        self.binary = Path(binary).resolve()
        self.temp = tempfile.TemporaryDirectory(prefix="m3m-historical-")
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / "repo"
        self.env = dict(
            PATH="/usr/bin:/bin:/opt/homebrew/bin",
            HOME=str(self.root / "home"),
            TMPDIR=str(self.root),
            M3M_STORE=str(self.root / "store"),
            XDG_DATA_HOME=str(self.root / "data"),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Review",
            GIT_COMMITTER_NAME="Review",
            GIT_AUTHOR_EMAIL="review@example.invalid",
            GIT_COMMITTER_EMAIL="review@example.invalid",
            GIT_AUTHOR_DATE="2026-02-01T00:00:00Z",
            GIT_COMMITTER_DATE="2026-02-01T00:00:00Z",
            M3M_SESSION="archive",
        )
        self.history = []
        self.files = {}
        self.links = []
        if base is None:
            self.repo.mkdir()
            (self.root / "home").mkdir()
            self.git("init", "-q", "-b", "main")
            self.advance(archive.before, "base")
            for i, mem in enumerate(archive.background):
                self.m3m("link", *mem["spans"], "--reason", mem["reason"], check=True)
            self.advance(archive.review, "review")
        else:
            # Closed CLI processes, no live database connections or inherited
            # model state. Keep the cloned Git identity with its private store.
            shutil.copytree(base.root, self.root, dirs_exist_ok=True)
            self.files = base.files.copy()
        self.initial_head = self.git("rev-parse", "HEAD")

    def advance(self, files, label):
        for p in self.files.keys() - files.keys():
            (self.repo / p).unlink()
        for name, body in files.items():
            if self.files.get(name) == body:
                continue
            p = self.repo / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
        self.files = files.copy()
        self.git("add", "-f", "-A")
        self.git("commit", "-q", "-m", label)
        self.initial_head = self.git("rev-parse", "HEAD")

    def begin(self, who):
        self.env["M3M_SESSION"] = who
        self.session_start = self.hook(
            "session-start", dict(hook_event_name="SessionStart", source="startup")
        )

    def status(self):
        return json.loads(self.m3m("status", "--json", check=True)[1])

    def entries(self):
        return self.status()["proposed"]["entries"]

    def tool(self, name, args):
        if name == "read":
            if args["path"] == "m3m/SKILL.md":
                return SKILL, ""
            path, first, last = range_for(args["path"], self.files)
            lines = self.files[path].splitlines()
            data = lines[first - 1 : min(last, first + 31)]
            while len(data) > 1 and len("\n".join(data)) > 2100:
                data.pop()
            if not data or len(data[0]) > 4000:
                raise ValueError("Line too long for the review interface. Use search.")
            absolute = str(self.repo / path)
            hook = self.after(
                "Read",
                dict(file_path=absolute, offset=first, limit=len(data)),
                dict(
                    type="text",
                    file=dict(
                        filePath=absolute,
                        startLine=first,
                        numLines=len(data),
                        totalLines=len(lines),
                        content="\n".join(data) + "\n",
                    ),
                ),
            )
            out = "\n".join(f"{i} {s}" for i, s in enumerate(data, first))
            return f"{path} ({len(lines)} lines)\n" + out, hook
        if name == "search":
            phrase = args["query"].strip().casefold()
            if not 1 <= len(phrase) <= 140:
                raise ValueError("Search requires one literal phrase.")
            path = args.get("path", "")
            out = []
            for p in sorted(self.files):
                if not p.startswith(path):
                    continue
                lines = self.files[p].splitlines()
                if phrase in p.casefold():
                    out.append(f"{p} ({len(lines)} lines)")
                for i, s in enumerate(lines, 1):
                    ix = s.casefold().find(phrase)
                    if ix >= 0:
                        out.append(f"{p}:{i} " + s[max(0, ix - 90) : ix + 145])
                        if len(out) >= 12:
                            break
                if len(out) >= 12:
                    out = out[:12] + ["Limit reached. Narrow the search by path."]
                    break
            return "\n".join(out) or "No matches.", ""
        if name == "m3m":
            argv = historical_cli(args["command"], self.files)
            rc, out, err = self.m3m(*argv)
            if rc == 0 and argv[0] == "link" and "--reason" in argv:
                self.links.append(dict(spans=argv[1:-2], reason=argv[-1]))
            text = "\n".join(filter(None, [out, err]))
            if len(text) > 3600:
                text = text[:3600] + "\n[Output limited to 3600 characters. Use a narrower selection.]"
            return (f"exit {rc}: " if rc else "") + text, ""
        raise ValueError("Use read, search, or m3m.")


def preflight(archive, binary):
    with closing(Frozen(archive, binary)) as base:

        def check(frozen):
            return {r["reason"] for r in frozen.entries()}

        existing = check(base)
        print("baseline", len(existing), flush=True)
        if existing != {m["reason"] for m in archive.background}:
            raise AssertionError("Initial store lost a historical assertion")
        with closing(Frozen(archive, binary, base)) as review:
            assert check(review) == existing
            review.begin("reviewer")
            rc, _, _ = review.m3m(
                "link", *REFERENCE["spans"], "--reason", REFERENCE["reason"], check=True
            )
            assert rc == 0 and check(review) == existing | {REFERENCE["reason"]}
            review.advance(archive.later, "later")
            review.begin("developer")
            answer = review.act("read", dict(path=DOCTOR + ":158-177"))
            assert REFERENCE["reason"] in answer
            print("Matched reference on later read", len(answer), "characters", flush=True)
            head = review.initial_head
        with closing(Frozen(archive, binary, base)) as other:
            assert check(other) == existing
            other.advance(archive.later, "later")
            other.begin("developer")
            assert REFERENCE["reason"] not in other.act("read", dict(path=DOCTOR + ":158-177"))
            assert other.initial_head == head
            print("Matched heads", head, "isolated stores", flush=True)
