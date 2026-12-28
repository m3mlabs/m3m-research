"""Join requests to hook positions and counter groups in M, releasing no user commands."""

import argparse
import re
from pathlib import Path

from .collect import sha
from .effects import DEST, lines_of
from .handoff import previous
from .score import get, lines
from .ticket_evidence import CLI

METER = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
START = re.compile(
    r"\bm3m\s+(?:lookup|status|show|link|review|drift|confirm|update|supersede|retire)\b"
)


def kind(b):
    tool, params = b["name"], b["input"]
    if tool == "Skill":
        assert params["skill"] == "m3m:m3m"
    if tool != "Bash":
        return tool
    cmd = params.get("command", "").strip()
    if m := CLI.match(cmd):
        return m[1]
    if START.search(cmd):
        return "other_m3m"
    if re.search(r"\bgit\s+(?:log|diff|status|show)\b", cmd):
        return "git"
    if "worklog" in cmd or "discussion.txt" in cmd or "request.txt" in cmd:
        return "worklog"
    return "shell"


def recover(raw, log):
    groups = []
    calls = {}
    denials, results = set(), {}
    for t in log["trace"]:
        key = t["kind"]
        if key == "result":
            denials.update(i["tool_use_id"] for i in t.get("permission_denials") or [])
        if key == "tool_results":
            for r in t["results"]:
                assert r["id"] not in results
                results[r["id"]] = (t["t"], r["error"])
        if key != "response":
            continue
        meter = [t["usage"][v] for v in METER]
        if not groups or groups[-1] != meter:
            groups.append(meter)
        for b in t["visible"]:
            if b["type"] == "tool_use":
                assert b["id"] not in calls
                calls[b["id"]] = (len(groups), t["t"], kind(b))
    assert len(calls) == raw["calls"]
    assert len(denials) == raw["denied"] and denials <= calls.keys()
    assert results.keys() <= calls.keys()
    hooks = [
        h
        for h in sorted(log["hooks"], key=lambda r: r["t"])
        if h["event"] in ("SessionStart", "PostToolUse", "PostToolUseFailure")
    ]
    keyed = {}
    for i, (e, h) in enumerate(zip(raw["returns"], hooks, strict=True)):
        assert e["step"] == i
        if h.get("tool_use_id"):
            k = h["tool_use_id"]
            assert k not in keyed
            keyed[k] = i
    assert keyed.keys() <= calls.keys()
    # Preserve ordering even if results are encountered after later requests.
    times = {t for _, t, _ in calls.values()} | {t for t, _ in results.values()}
    times.update(h["t"] for h in hooks)
    rank = {t: i + 1 for i, t in enumerate(sorted(times))}
    actions = []
    for k, (group, t, action) in calls.items():
        step = keyed.get(k)
        rec = dict(group=group, request=rank[t], action=action)
        if k in denials:
            rec["denied"] = True
        if step is not None:
            rec.update(step=step, hook=rank[hooks[step]["t"]])
        if k in results:
            end, err = results[k]
            rec["result"] = rank[end]
            if err:
                rec["error"] = True
        actions.append(rec)
    return dict(id=raw["id"], arm=raw["arm"], session=raw["session"], groups=groups, calls=actions)


def main(parent):
    out = []
    for raw in lines_of("ticket-returns"):
        trial = previous(parent / "tickets" / raw["id"] / raw["arm"])
        p = trial / "session.json"
        assert sha(p) == raw["session"]
        out.append(recover(raw, get(p)))
    lines(DEST / "ticket-requests.jsonl", out)
    print("Sessions", len(out), "calls", sum(len(t["calls"]) for t in out))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    main(p.parse_args().root.resolve())
