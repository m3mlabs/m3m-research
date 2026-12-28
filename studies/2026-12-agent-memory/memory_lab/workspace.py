"""Each role gets an isolated Git copy, versioned files and a private m3m store."""

import json
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

from .episodes import BASE, snapshot
from .grade import smoke

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "templates/skill.txt").read_text()
PREFIX = (ROOT / "templates/context.txt").read_text().split("If `m3m` announces")[0].strip()
ID = re.compile(r"m-[a-f0-9]{6,32}")
SELECT = re.compile(r"^([a-zA-Z0-9_/.-]+?)(?::[1-9]\d*(?:-[1-9]\d*)?)?$")


def clean_key(selection):
    match = SELECT.fullmatch(selection)
    if match and match[1] in BASE:
        return match[1]
    raise ValueError("Only listed project files and their line ranges are available.")


def cli(command):
    """Validate a restricted argv. Never use a shell or accept sources outside this world."""
    args = shlex.split(command)
    if args and args[0] == "m3m":
        args.pop(0)
    if not args or args == ["--help"]:
        return ["--help"]
    verb, tail = args[0], args[1:]
    if verb not in ("link", "lookup", "drift", "show", "status", "update", "retire", "confirm"):
        raise ValueError(
            "Unknown command. Available: link, lookup, drift, status, show, update, retire, confirm."
        )
    if tail == ["--help"]:
        return args
    if verb == "lookup" and len(tail) == 1:
        clean_key(tail[0])
        return args
    if (
        (verb == "status" and tail in ([], ["--summary"]))
        or (verb == "drift" and tail in ([], ["--all"]))
        or (verb == "show" and len(tail) == 1 and ID.fullmatch(tail[0]))
    ):
        return args
    if verb not in ("link", "update", "retire", "confirm"):
        raise ValueError(f"Use m3m {verb} --help and pass simple arguments.")
    pos, options = [], {}
    while tail:
        token = tail.pop(0)
        if token in ("--reason", "--expect", "--replaces") and tail:
            options[token] = tail.pop(0)
        elif token == "--keep-reason":
            options[token] = True
        else:
            pos.append(token)
    if verb == "link":
        if not 1 <= len(pos) <= 8:
            raise ValueError("link takes one to eight selections.")
        for s in pos:
            clean_key(s)
    elif len(pos) != 1 or not ID.fullmatch(pos[0]):
        raise ValueError("Expected one m-ID for this command.")
    if "--reason" in options and (len(options["--reason"]) > 1600 or not options["--reason"].strip()):
        raise ValueError("Reason must be 1-1600 characters.")
    if "--expect" in options and not re.fullmatch(r"[0-9a-f.]{6,256}", options["--expect"]):
        raise ValueError("Use the token returned by m3m.")
    if "--replaces" in options and not ID.fullmatch(options["--replaces"]):
        raise ValueError("Supply an m-ID to replace.")
    return [verb] + pos + [s for k, v in options.items() for s in ([k] if v is True else [k, v])]


class Workspace:
    def __init__(self, ep, role, binary, records=()):
        self.ep = ep
        self.role = role
        self.binary = Path(binary).resolve()
        self.temp = tempfile.TemporaryDirectory(prefix="m3m-replay-")
        root = Path(self.temp.name).resolve()
        self.repo = root / "repo"
        self.repo.mkdir()
        (root / "home").mkdir()
        self.env = dict(
            PATH="/usr/bin:/bin:/opt/homebrew/bin",
            HOME=str(root / "home"),
            TMPDIR=str(root),
            M3M_STORE=str(root / "store"),
            XDG_DATA_HOME=str(root / "data"),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Release",
            GIT_COMMITTER_NAME="Release",
            GIT_AUTHOR_EMAIL="lab@example.invalid",
            GIT_COMMITTER_EMAIL="lab@example.invalid",
            GIT_AUTHOR_DATE="2026-01-01T00:00:00Z",
            GIT_COMMITTER_DATE="2026-01-01T00:00:00Z",
            M3M_SESSION="reviewer",
        )
        self.history = []
        self.files = {}
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(root / "origin.git"))
        self.commit(snapshot(ep, False), "test: prepare review")
        for record in records:
            args = ["link", *record["spans"], "--reason", record["reason"]]
            for path in record["spans"]:
                clean_key(path)
            self.m3m(*args, check=True)
        if records:

            def canonical(rows):
                def normalize(span):
                    return re.sub(r":(\d+)$", r":\1-\1", span)

                return sorted((sorted(normalize(p) for p in row["spans"]), row["reason"]) for row in rows)

            if canonical(self.records()) != canonical(records):
                raise RuntimeError("Restored memory changed. Check adjusted anchors before replay.")
        if role == "reader":
            self.commit(snapshot(ep, True), "test: prepare release")
            self.env["M3M_SESSION"] = "developer"
        self.initial_head = self.git("rev-parse", "HEAD")
        self.session_start = self.hook(
            "session-start", dict(hook_event_name="SessionStart", source="startup")
        )

    def close(self):
        self.temp.cleanup()

    def invoke(self, argv, *, event=None, check=True):
        p = subprocess.run(
            argv,
            cwd=self.repo,
            env=self.env,
            timeout=12,
            capture_output=True,
            text=True,
            input=json.dumps(event) if event else None,
        )
        if check and p.returncode:
            raise RuntimeError((argv[0:2], p.returncode, p.stderr, p.stdout))
        return p.returncode, p.stdout.strip(), p.stderr.strip()

    def git(self, *args):
        return self.invoke(["git", *args])[1]

    def m3m(self, *args, check=False):
        return self.invoke([str(self.binary), *args], check=check)

    def commit(self, files, subject):
        self.files.update(files)
        for name, s in files.items():
            p = self.repo / name
            p.parent.mkdir(exist_ok=True)
            p.write_text(s)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", subject)

    def hook(self, verb, event):
        event.update(session_id=self.env["M3M_SESSION"], cwd=str(self.repo))
        _, out, _ = self.invoke([str(self.binary), "hook", verb, "--harness", "claude-code"], event=event)
        if out.startswith("{"):
            return json.loads(out)["hookSpecificOutput"]["additionalContext"]
        return out

    def after(self, name, inp, resp):
        return self.hook(
            "read",
            dict(hook_event_name="PostToolUse", tool_name=name, tool_input=inp, tool_response=resp),
        )

    def records(self):
        # These review sessions only create proposed mems on a blank store.
        if self.role != "writer" and self.env["M3M_SESSION"] != "reviewer":
            raise ValueError("Only export at the review checkpoint, before the handoff")
        _, out, _ = self.m3m("status", "--json", check=True)
        rows = json.loads(out)["proposed"]["entries"]

        def selection(side):
            suffix = "" if side["whole_file"] else f":{side['start']}-{side['end']}"
            return side["path"] + suffix

        return [dict(spans=[selection(s) for s in r["sides"]], reason=r["reason"]) for r in rows]

    def tool(self, name, args):
        hook = ""
        if name == "read":
            path = args["path"]
            if path == "m3m/SKILL.md":
                return SKILL, hook
            data = self.files[path]
            p = str(self.repo / path)
            hook = self.after(
                "Read",
                dict(file_path=p),
                dict(
                    type="text",
                    file=dict(
                        filePath=p,
                        startLine=1,
                        numLines=len(data.splitlines()),
                        totalLines=len(data.splitlines()),
                        content=data,
                    ),
                ),
            )
            numbered = "\n".join(f"{i} {line}" for i, line in enumerate(data.splitlines(), 1))
            return f"{path}\n{numbered}", hook
        if name == "search":
            q = args["query"]
            if len(q) > 150 or not q.strip():
                raise ValueError("Provide one literal term or phrase, up to 150 characters.")
            hits = [
                f"{p}:{i}: {s}"
                for p in sorted(self.files)
                for i, s in enumerate(self.files[p].splitlines(), 1)
                if q.casefold() in s.casefold() or q.casefold() in p.casefold()
            ]
            out = "\n".join(hits[:50]) or "No matches."
            return out, hook
        if name == "m3m":
            argv = cli(args["command"])
            if self.role == "writer" and argv[0] == "confirm":
                raise ValueError("This reviewer cannot independently confirm its own work.")
            code, out, err = self.m3m(*argv)
            text = (("\n".join(filter(None, [out, err]))) or f"exit {code}")[:4500]
            return (f"exit {code}: " if code else "") + text, hook
        if name == "test":
            return smoke(self.files), hook
        if name == "edit" and self.role == "reader":
            path, old, new = args["path"], args["old"], args["new"]
            if path not in self.files or not path.endswith(".py"):
                raise ValueError("Edit one listed Python file.")
            if not old or old == new or self.files[path].count(old) != 1:
                raise ValueError(
                    "Old text must match once and new text must change it. Read the file and try again."
                )
            original = self.files[path]
            revised = original.replace(old, new)
            if len(revised) > 6000 or "\x00" in revised:
                raise ValueError("File exceeds the 6,000-character policy module limit.")
            self.commit({path: revised}, "test: save policy edit")
            p = str(self.repo / path)
            hook = self.after(
                "Edit",
                dict(file_path=p, old_string=old, new_string=new),
                dict(filePath=p, oldString=old, newString=new, originalFile=original),
            )
            return f"Edited and saved {path}.", hook
        raise ValueError("Tool unavailable.")

    def act(self, name, args):
        try:
            out, hook = self.tool(name, args)
            error = False
        except (KeyError, ValueError, IndexError, TypeError, AttributeError) as exc:
            out, hook, error = f"Tool error: {exc}", "", True
        event = dict(name=name, args=args, output=out, hook=hook, error=error)
        self.history.append(event)
        return out + ("\n\n" + hook if hook else "")
