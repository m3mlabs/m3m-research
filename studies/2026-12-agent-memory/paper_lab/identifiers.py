"""Trace exact, versioned decision numbers in the two handoff experiments."""

import argparse
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from .answers import final
from .continuity import inputs
from .effects import DEST, data
from .handoff import previous
from .history import TARGET, background, signoff, sources
from .observe import events, routes
from .score import get, integrity, lines

MARKER = re.compile(r"(?<![A-Za-z0-9])[JF]\d{4}-\d+(?![A-Za-z0-9])")


def markers(value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    # A serialized tool response may be clipped inside JSON. Recover the boundary
    # after a newline or tab even when full JSON decoding is impossible.
    return set(MARKER.findall(re.sub(r"\\[nrt](?=[JF]\d{4}-)", " ", text)))


@lru_cache(None)
def base(k):
    c, docs, question, seal, _ = inputs(k)
    original = markers([*sources(c), docs, background(c), question])
    ids = [
        signoff(c, j, v)[2]
        for j, level in enumerate(c["levels"])
        if level == "handover"
        for v in (0, 1)
    ]
    assert len(set(ids)) == 4 and original.isdisjoint(ids)
    return ids, seal["seal"], question


def trace(session, row, source, ids):
    raw = sorted(
        (v for v in session["hooks"] if v["event"] in ("PostToolUse", "PostToolUseFailure")),
        key=lambda v: v["t"],
    )
    tools = events(session)
    assert [q["t"] for q in raw] == [q["t"] for q in tools]
    edit = next((e for e in tools if e["attempt"]), None)
    if edit is None:
        assert not int(row["submitted"])
    else:
        assert edit["start"] and int(row["timed"])
    boundary = edit["start"] if edit else float("inf")
    calls = [
        (r["t"], v)
        for r in session["trace"]
        if r["kind"] == "response"
        for v in r["visible"]
        if v["type"] == "tool_use"
    ]
    instants = sorted({t for t, v in calls} | {r["t"] for r in raw})
    ranks = {t: i for i, t in enumerate(instants, 1)}
    receipts = []

    def log(text, route, clock=0, step=0):
        codes = markers(text).intersection(ids)
        if codes:
            receipts.append([ranks.get(clock, 0), step, route, sorted(codes)])

    for h in session["hooks"]:
        if h["event"] == "SessionStart":
            log(h.get("hook", ""), "initial")
    shown = {
        v["id"]: v for r in session["trace"] if r["kind"] == "tool_results" for v in r["results"]
    }
    for step, (e, h) in enumerate(zip(tools, raw, strict=True), 1):
        t = e["t"]
        if t >= boundary:
            continue
        manual, search = routes(e)
        if e["failed"]:
            preview = shown.get(h.get("tool_use_id"), {}).get("preview", "")
            log([preview, e.get("error"), e["result"]], "failure", t, step)
            continue
        log(e["result"], "explicit" if manual else "search" if search else "read", t, step)
        log(e["hook"], "search_hook" if search else "read_hook", t, step)
    for t, v in calls:
        if t > boundary:
            continue
        is_edit = edit and raw[tools.index(edit)].get("tool_use_id") == v["id"]
        log(v["input"], "edit" if is_edit else "request", t)
    message = final(session, "opus")
    return dict(
        cutoff=ranks.get(boundary, 0),
        events=sorted(receipts),
        program=sorted(markers(source.get(TARGET, "")).intersection(ids)),
        answer=sorted(markers(message).intersection(ids)),
        message_hash=hashlib.sha256(message.encode()).hexdigest(),
    )


def panel(root, study):
    for row in data(study + "-sessions"):
        k, a = row["id"], row["arm"]
        path = previous(root / study / k / a)
        ids, seal, prompt = base(k)
        assert seal == row["seal"] and get(path / "request.json")["prompt"] == prompt
        assert integrity(path)["hashes"]["session.json"] == row["session_hash"]
        writer = a if study == "continuity" else "responsible"
        old = previous(root / "ownership" / k / writer)
        assert integrity(old)["hashes"]["session.json"] == row["writer"]
        asked = markers(get(old / "request.json")["prompt"])
        assert set(ids[1::2]) <= asked
        yield dict(
            id=k,
            arm=a,
            numbers=ids,
            seal=seal,
            session_hash=row["session_hash"],
            writer=row["writer"],
            upstream=sorted(asked.intersection(ids)),
            **trace(get(path / "session.json"), row, get(path / "source.json"), ids),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=["continuity", "merge"])
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    results = list(panel(args.root.resolve(), args.study))
    lines(DEST / (args.study + "-identifiers.jsonl"), results)
    print(len(results), "marker traces")
