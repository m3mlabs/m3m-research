"""Authenticate K's ordinary handoff files and prepare masked file ratings."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .claims import labels
from .effects import DEST, data, lines_of
from .handoff import previous
from .history import sources
from .ownership import FRAME
from .score import get, integrity, lines, table
from .workscore import card
from .writer_signal import ticket_flags

# The only two writes not done through the editor are fixed, quoted literal lines.
# Parse data, never evaluate even a fraction of a participant command.
PRINTED = re.compile(
    r"""printf '%s\\n%s\\n' "([^"$\\\x60\n]+)" "([^"$\\\x60\n]+)" > \$H/(F\d+-\d+\.txt)"""
)
IN_TASK = {"delivery/intake.py", "tests/test_intake.py"}


def extra(submission):
    return [f for f in submission["files"] if f["path"] not in IN_TASK]


def safe(name):
    return (
        re.fullmatch(r"(?:docs|worklog/[a-z]+/2026-(?:10|12))/[A-Za-z0-9_-]+\.(?:txt|md)", name)
        is not None
    )


def hash_text(x):
    return hashlib.sha256(x.encode()).hexdigest()


def reconstruct(c, item, session):
    name = item["path"]
    assert safe(name) and item["state"] == "created"
    method = []
    value = None
    for h in session["hooks"]:
        if h["event"] != "PostToolUse" or h["tool_name"] not in ("Write", "Edit", "Bash"):
            continue
        arg = json.loads(h["input"])
        if h["tool_name"] == "Bash":
            cmd = arg["command"]
            if cmd.startswith("H=worklog/handoffs/2026-10 && "):
                for a, b, key in PRINTED.findall(cmd):
                    if name == "worklog/handoffs/2026-10/" + key:
                        assert value is None
                        value = f"{a}\n{b}\n"
                        method.append("literal")
            continue
        if Path(arg["file_path"]).as_posix() != name:
            continue
        if h["tool_name"] == "Write":
            assert value is None
            value = arg["content"]
            method.append("editor")
        else:
            assert value.count(arg["old_string"]) == 1
            value = value.replace(arg["old_string"], arg["new_string"])
            method.append("edit")
    assert value and "\x00" not in value
    if "de[redacted]" in value:
        assert "docs/desk-transfer.txt" in sources(c)[1]
        value = value.replace("de[redacted]", "desk-transfer.txt")
        method.append("fixture")
    assert "[redacted]" not in value and hash_text(value) == item["blob"], name
    assert ticket_flags(c, value) == item["tickets"]
    return value, "+".join(method)


def recover(parent):
    methods = Counter()
    workers = {(r["id"], r["arm"]): r for r in data("ownership-writers")}
    cards = {}
    proof = []
    for rec in lines_of("ownership-probes"):
        k, arm = rec["id"], rec["arm"]
        folder = previous(parent / "ownership" / k / arm)
        token = integrity(folder)["hashes"]["session.json"]
        assert workers[k, arm]["session_hash"] == token
        assert get(folder / "changes.json") == rec["files"]
        files = extra(rec)
        if not files:
            continue
        session = get(folder / "session.json")
        for f in files:
            text, how = reconstruct(FRAME[k], f, session)
            methods[how] += 1
            key = f["blob"]
            assert key not in cards
            cards[key] = card(
                FRAME[k],
                dict(key=key, reason=text, sites=[dict(path=f["path"], whole=True)], schema=[]),
            )
            proof.append(dict(id=k, arm=arm, writer=token, path=f["path"], key=key, how=how))
    assert len(cards) == 87
    # Each key is the digest of the complete file. Sort by a second hash to
    # make numbering unrelated to arm, job, submitted order or the writer.
    lines(DEST / "filing-cards.jsonl", [cards[k] for k in sorted(cards, key=hash_text)])
    table(DEST / "filing-recovery.csv", proof)
    print("Verified file hashes", len(cards), methods)


def grade():
    status = labels("filing", lines_of("filing-cards"), True)
    table(DEST / "filing-labels.csv", sorted(status.values(), key=lambda r: r["index"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["recover", "grade"])
    p.add_argument("--root", type=Path, default=Path(".."))
    args = p.parse_args()
    if args.phase == "recover":
        recover(args.root.resolve())
    else:
        grade()
