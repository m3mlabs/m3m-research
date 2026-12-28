"""Measure evidence in worker prompts and returned tools without retaining their conversations."""

import argparse
import re
from pathlib import Path

from .collect import sha
from .design import plan
from .effects import DEST, data
from .handoff import previous
from .history import signoff
from .observe import MANUAL, PERSIST, events, find_record, normalized, routes
from .score import get, table


def ticket_flags(c, material):
    return "".join(str(int(signoff(c, j, 1)[2] in material)) for j in range(6))


def final(data):
    responses = [r.get("result", "") for r in data["trace"] if r["kind"] == "result"]
    if not responses:
        responses = [r["text"] for r in data["trace"] if r["kind"] == "agent_message"]
    return responses[-1] if responses else ""


def exposure(c, path):
    rows = get(path / "session.json")
    prompt = normalized(get(path / "request.json")["prompt"])
    steps = events(rows)
    links = set()
    direct = set()
    searches = set()
    reads = set()
    policy = False
    for item in steps:
        if item["failed"]:
            continue
        manual, search = routes(item)
        answer = normalized(item["result"])
        policy |= "Approved operational rules may be kept separately." in answer
        raw = normalized(item["hook"])
        for j in range(6):
            if 0 in find_record(c, j, "memo", raw):
                links.add(j)
                (searches if search else reads).add(j)
            if manual and 0 in find_record(c, j, "memo", answer):
                direct.add(j)
    message = final(rows)
    refusals = [
        str(d.get("tool_input", {}).get("command", ""))
        for t in rows["trace"]
        if t["kind"] == "result"
        for d in t.get("permission_denials", [])
    ]
    old = links | direct
    changed = set(c["changed"])
    return dict(
        current_prompt=sum(1 in find_record(c, j, "archive", prompt) for j in range(6)),
        retention_seen=int(policy),
        old_hook=len(links),
        old_search=len(searches),
        old_read=len(reads),
        old_explicit=len(direct),
        old_unique=len(old),
        revisions_seen=len(old & changed),
        stale_exposure="".join(str(int(j in old and j in changed)) for j in range(6)),
        tickets_in_reply=ticket_flags(c, message),
        reply_m3m=int(bool(re.search(r"\bm3m\b", message, re.I))),
        reply_nonempty=int(bool(message.strip())),
        permission_denials=len(refusals),
        denied_memory_read=sum(bool(MANUAL.search(x)) for x in refusals),
        denied_memory_write=sum(bool(PERSIST.search(x)) for x in refusals),
        successful_memory_tools=sum(
            not r["failed"] and (routes(r)[0] or r["tool"] == "Skill" and "m3m" in r["action"])
            for r in steps
        ),
    )


def check(root, prefix):
    by = {c["id"]: c for c in plan()}
    result = []
    for row in data(prefix + "-writers"):
        k, start = row["id"], row["start"]
        path = previous(root / k / start)
        assert sha(path / "session.json") == row["session_hash"]
        metrics = exposure(by[k], path)
        assert metrics["current_prompt"] == 6
        if start == "capture":
            assert metrics["old_unique"] == 0
        result.append(dict(id=k, start=start, **metrics))
    table(DEST / f"{prefix}-signals.csv", result)
    for name in ("capture", "upkeep"):
        sub = [r for r in result if r["start"] == name]
        if sub:
            print(
                name,
                len(sub),
                {
                    k: (sum(bool(r[k]) for r in sub), sum(r[k] for r in sub))
                    for k in sub[0]
                    if isinstance(sub[0][k], int)
                },
            )
            print("All revised returned", sum(r["revisions_seen"] == 3 for r in sub))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--prefix", choices=("handoff", "additional"), default="handoff")
    opts = parser.parse_args()
    check(opts.root, opts.prefix)
