"""Timing of suggestions, concurrent reads, denials and follow-ups in two release panels."""

import argparse
import re
from pathlib import Path

from .effects import DEST
from .history import SCHEMA, TARGET, sources
from .observe import MANUAL, events, normalized
from .score import get, lines
from .second_read import entries

SUGGEST = re.compile(r"m3m lookup (\S+)")
LOOKUP = re.compile(r"\bm3m\s+lookup\b")
FILTERED = ("[redacted]", "[removed]")
PATHS = (SCHEMA, TARGET)


def flags(action, tool):
    shell = tool == "Bash"
    return dict(
        tool=tool,
        path=any(v in action for v in PATHS),
        filtered=any(v in action for v in FILTERED),
        manual=shell and bool(MANUAL.search(action)),
        lookup=shell and bool(LOOKUP.search(action)),
    )


def extract(c, data, submission):
    tools = events(data)
    edit = next((r for r in tools if r["attempt"]), None)
    if edit is None:
        assert submission.get(TARGET) == sources(c)[0][TARGET]
    bound = edit["start"] if edit else float("inf")
    assert bound is not None
    raw = sorted(
        (v for v in data["hooks"] if v["event"] in ("PostToolUse", "PostToolUseFailure")),
        key=lambda v: v["t"],
    )
    assert [v["t"] for v in raw] == [v["t"] for v in tools]
    requests = {
        v["id"]: (x["t"], v)
        for x in data["trace"]
        if x["kind"] == "response"
        for v in x["visible"]
        if v["type"] == "tool_use"
    }
    denials = {
        d["tool_use_id"]: d
        for x in data["trace"]
        if x["kind"] == "result"
        for d in x["permission_denials"] or []
    }
    # Use within-session ranks only. Preserve ties between request and result times.
    order = sorted({v["t"] for v in raw} | {t for t, _ in requests.values()})

    def stamp(t):
        return order.index(t) + 1 if t is not None else 0

    calls = []
    ids = set()
    for i, (r, item) in enumerate(zip(raw, tools, strict=True), 1):
        k = r.get("tool_use_id")
        if k:
            assert k not in ids
            ids.add(k)
        msg = normalized(item["hook"])
        operands = SUGGEST.findall(msg)
        calls.append(
            dict(
                step=i,
                start=stamp(item["start"]),
                end=stamp(item["t"]),
                **flags(item["action"], item["tool"]),
                failed=item["failed"],
                denied=k in denials,
                clip=item["truncated"],
                suggestion=bool(operands),
                specific=any(p in word for word in operands for p in PATHS),
                count="not shown." in msg,
                skipped="no room in this call" in msg,
            )
        )
    absent = []
    for k, (t, v) in requests.items():
        if k in ids:
            continue
        arg = v.get("input", {})
        act = arg.get("command", str(arg)) if isinstance(arg, dict) else str(arg)
        absent.append(dict(start=stamp(t), denied=k in denials, **flags(act, v["name"])))
    for k, d in denials.items():
        if k not in requests and k not in ids:
            absent.append(
                dict(
                    start=0,
                    denied=True,
                    **flags(d.get("tool_input", {}).get("command", ""), d["tool_name"]),
                )
            )
    assert sum(q["denied"] for q in calls + absent) == len(denials)
    return dict(
        edit=tools.index(edit) + 1 if edit else 0,
        limit=stamp(bound) if edit else 0,
        returns=calls,
        no_hook=absent,
    )


def gather(base, panel):
    for path, c, record, submission in entries(base, panel):
        assert get(path / "request.json")["model"] == "opus"
        yield dict(**record, **extract(c, get(path / "session.json"), submission))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("panel", choices=("continuity", "merge"))
    p.add_argument("--root", type=Path, default=Path(".."))
    opts = p.parse_args()
    seq = list(gather(opts.root, opts.panel))
    assert seq and len({x["session_hash"] for x in seq}) == len(seq)
    lines(DEST / (opts.panel + "-notice.jsonl"), seq)
    print(len(seq), "sealed call chronologies")
