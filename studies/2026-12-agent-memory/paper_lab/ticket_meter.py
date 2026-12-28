"""Passive PostToolUse evidence. Store lengths and checksums for the two public files only."""

import hashlib
import json
import sys
from pathlib import Path


def capture(root, payload):
    if payload.get("hook_event_name") != "PostToolUse" or payload.get("tool_name") != "Read":
        return None
    file = (payload.get("tool_response") or {}).get("file")
    if not isinstance(file, dict) or not isinstance(file.get("content"), str):
        return None
    path = (root / file.get("filePath", "")).resolve()
    if path not in (root / "worklog/request.txt", root / "worklog/discussion.txt"):
        return None
    text = file["content"].replace("\r\n", "\n")
    return {
        "id": payload.get("tool_use_id"),
        "file": path.name,
        "first": file.get("startLine"),
        "count": file.get("numLines"),
        "total": file.get("totalLines"),
        "chars": len(text),
        "digest": hashlib.sha256(text.encode()).hexdigest(),
    }


if __name__ == "__main__":
    repo = Path(sys.argv[1]).resolve()
    result = capture(repo, json.load(sys.stdin))
    if result is not None:
        data = (json.dumps(result, allow_nan=False) + "\n").encode()
        with (repo.parent / "ticket-reads.jsonl").open("ab", buffering=0) as handle:
            handle.write(data)
