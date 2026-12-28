"""Derive request times and literal file-name hits. Never export command text or file contents."""

import argparse
import posixpath
from pathlib import Path

from native_lab.evidence import hook_event

from .collect import sha
from .effects import DEST, lines_of
from .handoff import previous
from .observe import routes
from .score import get, lines
from .ticket_prepare import THREAD
from .ticket_requests import recover

NAME = Path(THREAD).name


def request_name(b):
    if b["name"] != "Read":
        return False
    path = posixpath.normpath(b["input"].get("file_path", ""))
    return path == THREAD or path.endswith("/" + THREAD)


def classify(raw, session):
    action = recover(raw, session)
    # The two lists have the same order as first appearance in the native client stream.
    requests = [
        b
        for turn in session["trace"]
        if turn["kind"] == "response"
        for b in turn["visible"]
        if b["type"] == "tool_use"
    ]
    for b, c in zip(requests, action["calls"], strict=True):
        if request_name(b):
            c["named"] = True
    hooks = [
        h
        for h in sorted(session["hooks"], key=lambda h: h["t"])
        if h["event"] in ("SessionStart", "PostToolUse", "PostToolUseFailure")
    ]
    hits = []
    for h, e in zip(hooks, raw["returns"], strict=True):
        if h["event"] == "PostToolUseFailure":
            continue
        evt = hook_event(dict(h, tool_name=h.get("tool_name", "SessionStart")))
        manual, _ = routes(evt)
        if NAME in evt["hook"]:
            hits.append([e["step"], "hook"])
        if evt["tool"] in ("Glob", "Grep", "Read", "Bash") and NAME in evt["result"]:
            hits.append([e["step"], "manual" if manual else "ordinary"])
    action["hits"] = hits
    return action


def extract(root):
    for row in lines_of("unmarked-returns"):
        trial = previous(root / "unmarked" / row["id"] / row["arm"])
        path = trial / "session.json"
        assert sha(path) == row["session"]
        yield classify(row, get(path))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    args = p.parse_args()
    lines(DEST / "unmarked-requests.jsonl", extract(args.root.resolve()))
