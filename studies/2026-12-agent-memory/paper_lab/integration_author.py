"""Repeat the release writing instruction in isolated, tool-free Opus requests."""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from review.pack import PRIVATE
from review.writer_frame import CALLS

from .budget import claude_usage, guard, usage
from .collect import allocate, sha, write
from .packets import tag
from .prospective import P, parse, record, schedule
from .score import get, lines
from .share_notes import approve
from .strong import call
from .syntax import extended
from .writer_screen import INDEX, frozen

CLOSE = datetime(2026, 12, 24, 22, tzinfo=timezone.utc)
CEILING = 65
BASE = "integration-author"


def meter(folder, count):
    filename = folder / "opus.meter"
    history = (
        [json.loads(line) for line in filename.read_text().splitlines()]
        if filename.exists()
        else []
    )
    assert len(history) == count
    if count:
        assert history[-1]["windows"]
        if any(w["used"] >= CEILING for w in history[-1]["windows"]):
            raise SystemExit("Reached the release study plan limit")


def output(root, row):
    return root / BASE / f"{row['seq']:04d}.json"


def collect(root, retry):
    from .unmarked import inventory

    if len(list(inventory(root))) != 446:
        raise RuntimeError("Finish unmarked before these requests")
    meter(root / "unmarked", 446)
    folder = root / BASE
    folder.mkdir(exist_ok=True)
    queue = list(frozen(root))
    assert len(queue) == CALLS
    n = 0
    for row, _ in queue:
        path = output(root, row)
        if path.exists():
            assert row["seq"] == n + 1 and get(path)["assignment"] == row
            n += 1
    print("Verified previous releases", n, flush=True)
    meter(folder, n)
    start = time.monotonic()
    base = n
    for row, messages in queue[n:]:
        assert n + 1 == row["seq"]
        if datetime.now(timezone.utc) >= CLOSE:
            print("Reached time guard before call", n + 1, flush=True)
            return
        where = allocate(folder / "receipts" / str(n + 1), retry)
        where.mkdir(parents=True)
        trace_path = where / "trace.jsonl"
        started = time.time()
        write(where / "request.json", dict(started=started, assignment=row))
        data, trace = call(messages, trace_path, "opus")
        assert data["request_hash"] == row["request"]
        write(
            output(root, row),
            dict(
                data,
                assignment=row,
                started=started,
                trace=sha(trace_path),
                attempt=int(where.name[3:]),
            ),
        )
        guard(folder, "opus", CEILING, trace)
        if data["model"] != "claude-opus-5-5":
            raise RuntimeError("Unexpected model")
        n += 1
        print(
            "Integration",
            n,
            "of",
            CALLS,
            "mean",
            round((time.monotonic() - start) / (n - base), 3),
            flush=True,
        )


def parse_output(w, data):
    text = data["visible"]
    status, pos, reason = parse(text, "stop", len(w["menu"]))
    extra, _ = extended(dict(id=w["id"], visible=text, metrics=dict(finish="stop")), len(w["menu"]))
    assert not extra["accepted"] or status == "format"
    return dict(
        status=status,
        choice=pos,
        location=None if pos is None else w["menu"][pos],
        response=tag(text),
        message=tag(reason),
        words=len(reason.split()),
        prefix=extra["prefix"],
        expanded=extra["accepted"],
    ), reason


def verify(root, row):
    path = output(root, row)
    data = get(path)
    assert data["assignment"] == row and data["request_hash"] == row["request"]
    trace_dir = path.parent / "receipts" / str(row["seq"]) / f"try{data['attempt']:02d}"
    assert get(trace_dir / "request.json") == dict(started=data["started"], assignment=row)
    trace_file = trace_dir / "trace.jsonl"
    assert sha(trace_file) == data["trace"]
    trace = [json.loads(line) for line in trace_file.read_text().splitlines()]
    (init,) = [v for v in trace if v["kind"] == "init"]
    assert not init["tools"] and init["model"] == data["model"] == "claude-opus-5-5"
    assert init["claude_code_version"] == data["client"]
    assert not any(
        t.get("type") == "tool_use" for v in trace if v["kind"] == "response" for t in v["visible"]
    )
    (end,) = [v for v in trace if v["kind"] == "result"]
    assert not end["is_error"] and (end.get("result") or "") == data["visible"]
    assert usage(trace) == data["tokens"]
    return data, claude_usage(trace)


def extract(root, partial):
    authors = schedule()
    trial = [json.loads(t) for t in INDEX.read_text().splitlines()]
    folder = root / BASE
    log = folder / "opus.meter"
    limits = [json.loads(t) for t in log.read_text().splitlines()] if log.exists() else []
    tasks = {r["id"]: msg for r, msg in frozen(root)}
    aud, approved = [], []
    n = 0
    for w, row in zip(authors, trial, strict=True):
        assert w["id"] == row["id"]
        base = dict(id=w["id"], slot=w["slot"], project=w["project"], count=len(w["menu"]))
        if row["state"] != "enrolled":
            aud.append(dict(**base, status=row["state"]))
            continue
        base.update(seq=row["seq"], request_hash=row["request"])
        path = output(root, row)
        if not path.exists():
            assert partial
            aud.append(dict(**base, status="missing"))
            continue
        n += 1
        assert n == row["seq"]
        data, windows = verify(root, row)
        assert limits[n - 1]["windows"] == windows and windows
        portion, body = parse_output(w, data)
        if body:
            hidden = approve(body, tasks[w["id"]][1]["content"])
            if PRIVATE.search(body):
                hidden = "content screen"
            approved.append(
                dict(
                    id=w["id"],
                    hash=tag(body),
                    record_hash=tag(record(w, body)),
                    text="" if hidden else body,
                    omitted=hidden,
                )
            )
        aud.append(
            dict(
                **base,
                **portion,
                model=data["model"],
                client=data["client"],
                seconds=data["seconds"],
                **data["tokens"],
                receipt=sha(path),
                trace=data["trace"],
                peak=max(v["used"] for v in windows),
            )
        )
    assert len(limits) == n
    lines(P / "author-replies.jsonl", aud)
    lines(P / "author-text.jsonl", approved)
    print(n, "verified text-only sessions", len(approved), "strict saves")


def test():
    w = dict(id="synthetic", menu=[1, 0])
    for x, want, expansion in [
        ("SAVE 1 The old name remains valid.", "save", False),
        ("SKIP.", "skip", False),
        ("SAVE Site 2: Check both parent names.", "format", True),
        ("SAVE 3 Retain this note.", "site", False),
        ("SAVE 2 " + "word " * 66, "format", False),
    ]:
        row, body = parse_output(w, dict(visible=x))
        assert row["status"] == want and row["expanded"] == expansion
        if want == "save":
            assert row["location"] == 1 and row["message"] == tag(body)
        else:
            assert not body
    print("Validated release grammar")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["test", "collect", "extract"])
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--retry", action="store_true")
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    root = args.root.resolve()
    test()
    if args.action == "collect":
        collect(root, args.retry)
    elif args.action == "extract":
        extract(root, args.partial)
