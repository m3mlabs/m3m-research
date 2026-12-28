"""Replay a rejected request on a branch, without running model-written shell code."""

import argparse
import json
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

from field_lab.grade import safe
from field_lab.history import digest, pack
from native_lab.bundle import VERSIONS, require
from native_lab.evidence import records

from .archive import OUT
from .freeze import log
from .metrics import tools
from .reader_archive import load_later, load_readers, materialize
from .setup import workspace
from .wording_archive import load_wording
from .write import base, folder

DIAGNOSTIC = "A write on mainline takes committed content"
TOKEN = r"[0-9a-f]{8}(?:\.[0-9a-f]{8})+"
MID = r"m-[0-9a-f]{6}"
SPAN = r"(?:src|tests)/(?:[a-zA-Z_]+/)*[a-zA-Z_]+\.py:\d+(?:-\d+)?"


def checked_args(text):
    """Only the reviewed grammar, no shell, scripts, substitutions or arbitrary flags."""
    require(not any(c in text for c in "$\\\x60\n\r\0"), "Unexpected expansion")
    tokens = shlex.split(text)
    require(len(tokens) >= 5 and tokens[0] == "m3m", "Not an m3m call")
    cmd, rest = tokens[1], tokens[2:]
    args = []
    if cmd == "link":
        while rest and re.fullmatch(SPAN, rest[0]):
            args.append(rest.pop(0))
        require(0 < len(args) <= 8, "Invalid selections")
        if rest[:1] == ["--replaces"]:
            args.append(rest.pop(0))
    else:
        require(cmd == "update", "Not a link or update")
    if cmd == "update" or args[-1] == "--replaces":
        require(
            len(rest) >= 4
            and re.fullmatch(MID, rest[0])
            and rest[1] == "--expect"
            and re.fullmatch(TOKEN, rest[2]),
            "Bad version",
        )
        args.extend(rest[:3])
        rest = rest[3:]
        if rest == ["--keep-reason"]:
            return [cmd, *args, *rest]
    require(
        len(rest) == 2 and rest[0] == "--reason" and rest[1] and not rest[1].startswith("-"),
        "Invalid reason",
    )
    return [cmd, *args, *rest]


def at_attempt(files, tail):
    """Undo only the small, observed comment-only edits after a rejected request."""
    files = files.copy()
    for action in reversed(tail):
        if action["tool"] != "apply_patch":
            require(
                action["tool"] == "Bash"
                and not re.search(
                    r"write_(?:bytes|text)|sed -i|apply_patch|>\s*(?:tests/|src/)", action["action"]
                ),
                "Inspect a later tool",
            )
            continue
        lines = action["action"].splitlines()
        require(
            lines[0] == "*** Begin Patch"
            and lines[-1] == "*** End Patch"
            and lines[1].startswith("*** Update File: ")
            and lines[2] == "@@",
            "Check changes",
        )
        name = lines[1].split(": ", 1)[1]
        current = files[name]
        start = 0
        for hunk in "\n".join(lines[3:-1]).split("\n@@\n"):
            require(all(line.startswith(("+", "-")) for line in hunk.splitlines()), "Unexpected hunk")
            old, new = [
                "".join(s[1:] + "\n" for s in hunk.splitlines() if s.startswith(prefix))
                for prefix in "-+"
            ]

            def content(text):
                return [s for s in text.splitlines() if not s.lstrip().startswith("#")]

            require(new and content(new) == content(old), "Substantive follow-up")
            pos = current.index(new, start)
            current = current[:pos] + old + current[pos + len(new) :]
            start = pos + len(old)
        files[name] = current
    return files


def cases():
    for block, rows in [
        ("main", load_readers()),
        ("extended", load_later()),
        ("wording", load_wording()),
    ]:
        for r in rows:
            calls = []
            states = [{n["id"]: n["reason"] for n in r[phase]} for phase in ("initial", "after")]
            require(states[0] == states[1], "Review changed reader state")
            for m, t in zip(tools(r), r["tools"], strict=True):
                if m["write"] and DIAGNOSTIC in t["result"] and t["result"].startswith("Error:"):
                    calls.append((m["position"], checked_args(t["action"])))
            if calls:
                require(len(calls) == 1, "Multiple restrictions")
                yield block, r, *calls[0]


def trial(a, block, r, position, argv):
    i, arm = r["case"], r["arm"]
    parent = r["snapshot"]["head"]
    saved = a.stores / "wording" if block == "wording" else a.stores
    path = base(saved, i) if arm == "omit" else folder(saved, i, arm) / "saved"
    repo = a.source / (r["snapshot"]["project"] + ".git")
    pack(repo, a.cache, parent)
    with workspace(a, i, parent, path) as w:
        require(w.initial == r["initial"], "Mismatched writer state")
        files = materialize(a.source, r)
        interim = at_attempt(files, r["tools"][position:])

        def write(inputs):
            for name, text in inputs.items():
                p = safe(name, w.repo)
                require(
                    (
                        name.startswith(("tests/", "src/"))
                        or name == "docs/the_black_code_style/future_style.md"
                    )
                    and p.is_file()
                    and text is not None,
                    "Inspect patch path " + name,
                )
                p.write_text(text)

        write(interim)
        # One replacement depends on an ID generated inside that conversation.
        # Re-create its successful precursor and substitute only the new short ID.
        if "--replaces" in argv and argv[argv.index("--replaces") + 1] not in {
            n["id"] for n in w.initial
        }:
            require(r["id"] == "fc9e4d85658b", "Unknown precursor")
            args = checked_args(r["tools"][15]["action"])
            require(args[0] == "link", "Expected a single successful link")
            response = w.m3m(*args)
            new_id = log(w.store)[-1]["id"]
            require("proposed token=" + argv[-2] in response and new_id in response, "Precursor differs")
            argv = argv.copy()
            argv[argv.index("--replaces") + 1] = new_id

        def invoke():
            return subprocess.run(
                [w.cli, *argv], cwd=w.repo, env=w.env, text=True, timeout=45, capture_output=True
            )

        original = log(w.store)
        blocked = invoke()
        require(
            blocked.returncode and DIAGNOSTIC in blocked.stderr and original == log(w.store),
            "Expected refusal on main",
        )
        w.git("switch", "-q", "-c", "experiment/candidate")
        updated = invoke()
        final = None
        initial = None
        if updated.returncode == 0:
            events = log(w.store)[len(original) :]
            ids = {e["id"] for e in events if not e["retired"]}
            require(len(ids) == 1, f"Inspect branch events {r['id']} {updated.stdout[:120]}")
            initial = next(n["spans"] for n in records(w.facts()) if n["id"] in ids)
            write(files)
            visible = next(n for n in records(w.facts()) if n["id"] in ids)
            if "--reason" in argv:
                require(visible["reason"] == argv[-1], "Lost reason")
            final = dict(reason=visible["reason"], spans=visible["spans"])
        return dict(
            stage=block,
            position=position,
            kind=argv[0],
            main_refused=True,
            branch_accepted=updated.returncode == 0,
            linked=initial,
            followup=interim != files,
            final=final,
            failure=updated.stderr.strip() if updated.returncode else "",
        )


def main():
    p = argparse.ArgumentParser()
    for name in ("source", "stores", "cli"):
        p.add_argument("--" + name, required=True, type=lambda v: Path(v).resolve())
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    require(digest(a.cli.read_bytes()) == VERSIONS["engine_sha256"], "Wrong CLI")
    observations = {}
    with tempfile.TemporaryDirectory() as temporary:
        a.cache = Path(temporary).resolve()
        for block, r, position, argv in cases():
            value = trial(a, block, r, position, argv)
            observations[r["id"]] = value
            print(r["id"], value["kind"], value["branch_accepted"], flush=True)
    path = OUT / "forward-branch.json"
    if a.verify:
        require(json.loads(path.read_text()) == observations, "Replays differ")
    else:
        path.write_text(json.dumps(observations, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
