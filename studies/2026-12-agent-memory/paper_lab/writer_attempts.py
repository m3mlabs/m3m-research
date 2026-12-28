"""Distinguish a K writer's proposed commands from their permission and end state."""

import argparse
import hashlib
import re
from pathlib import Path

from .effects import DEST, data
from .handoff import previous
from .observe import PERSIST
from .ownership import FRAME
from .score import get, integrity, lines
from .writer_signal import ticket_flags


def category(cmd):
    if "--help" in cmd:
        assert not re.search(r"\bm3m\s+(?:link|update|confirm|retire)\s+(?!--help)", cmd)
        return "help"
    if "--reason" in cmd:
        return "reason"
    if '"reason"' in cmd:
        return "json"
    if "--keep-reason" in cmd:
        return "keep"
    assert " retire " in cmd
    return "retire"


def diagnosis(preview):
    if "already holds these same endpoints" in preview:
        return "same"
    if "first line is blank" in preview:
        return "blank"
    if "lines in the working tree" in preview:
        return "bounds"
    if "Error: selection" in preview:
        return "selection"
    return "other"


def extract(c, session):
    trace = session["trace"]
    refused = {
        d["tool_use_id"]: d
        for t in trace
        if t["kind"] == "result"
        for d in t.get("permission_denials", [])
    }
    returns = {
        v["id"]: (n, v)
        for n, t in enumerate(trace)
        if t["kind"] == "tool_results"
        for v in t["results"]
    }
    used = set()
    for n, t in enumerate(trace):
        if t["kind"] != "response":
            continue
        for item in t["visible"]:
            if item["type"] != "tool_use":
                continue
            text = item["input"].get("command", "")
            if not PERSIST.search(text):
                continue
            uid = item["id"]
            assert uid not in used and item["name"] == "Bash"
            used.add(uid)
            at, r = returns[uid]
            assert at > n
            preview = r["preview"]
            if uid in refused:
                assert refused[uid]["tool_input"]["command"] == text
                assert r["error"] and "denied" in preview
                status = "denied"
            elif r["error"]:
                status = "error"
            else:
                status = "returned"
            yield dict(
                command=hashlib.sha256(text.encode()).hexdigest(),
                issued=n,
                result=at,
                kind=category(text),
                verbs=PERSIST.findall(text),
                tickets=ticket_flags(c, text),
                status=status,
                diagnosis=diagnosis(preview) if status == "error" else "",
            )


def main(parent):
    attempts = []
    for row in data("ownership-writers"):
        k, arm = row["id"], row["arm"]
        path = previous(parent / "ownership" / k / arm)
        session = integrity(path)["hashes"]["session.json"]
        assert session == row["session_hash"]
        calls = list(extract(FRAME[k], get(path / "session.json")))
        assert sum(r["status"] == "denied" for r in calls) == int(row["denied_memory_write"])
        attempts.append(dict(id=k, arm=arm, start=row["start"], session=session, calls=calls))
    lines(DEST / "writer-attempts.jsonl", attempts)
    print("Checked", len(attempts), "writer sessions")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    main(p.parse_args().root.resolve())
