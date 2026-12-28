"""Text-only comparison on identical public packets. No tool use or project code."""

import argparse
import json
import tempfile
from pathlib import Path

from .budget import guard, usage
from .collect import allocate, write
from .local import packets
from .packets import clean, tag
from .repair import parse, request
from .subscribe import dispatch, text_only


def call(messages, log, model):
    system, body = messages
    assert (system["role"], body["role"]) == ("system", "user")
    with tempfile.TemporaryDirectory(prefix="public-answer-") as temp:
        root = Path(temp).resolve()
        repo = root / "empty"
        repo.mkdir()
        data = dispatch(text_only(model, system["content"]), root, repo, body["content"], log)
    if data["rc"]:
        raise RuntimeError(f"Review technical interruption at {log}")
    init = next(r for r in data["trace"] if r["kind"] == "init")
    if init["tools"]:
        raise RuntimeError("Tools should be unavailable")
    if any(
        t.get("type") == "tool_use"
        for r in data["trace"]
        if r["kind"] == "response"
        for t in r["visible"]
    ):
        raise RuntimeError("Unexpected tool use")
    end = next(r for r in data["trace"] if r["kind"] == "result")
    if end["is_error"]:
        raise RuntimeError(f"Check service at {log}")
    return dict(
        visible=end.get("result") or "",
        seconds=data["seconds"],
        tokens=usage(data["trace"]),
        model=init["model"],
        client=init["claude_code_version"],
        request_hash=tag(json.dumps(messages, separators=(",", ":"))),
    ), data["trace"]


def collect(folder, model, pct, again, first, last):
    items, queue = packets(folder)
    root = folder / "strong"
    root.mkdir(exist_ok=True)
    for i, row in enumerate([x for x in queue if x["copy"] == 0][first:last], first):
        packet = items[row["id"]]
        author = folder / "authors" / (packet["origin"] + ".json")
        if not author.exists():
            raise ValueError("Historical writing still in progress")
        note = json.loads(author.read_text())
        extras = dict(archive="", source=packet["source"], summary=clean(note["note"]))
        seen = {}
        for arm in row["arms"]:
            path = root / (row["id"] + f".0.{arm}.json")
            query = extras[arm]
            if path.exists():
                receipt = json.loads(path.read_text())
            elif query in seen:
                receipt = dict(seen[query], arm=arm, reuse=seen[query]["arm"])
                write(path, receipt)
            else:
                log = allocate(root / "receipts" / row["id"] / arm, again)
                log.mkdir(parents=True)
                out, trace = call(request(packet, query), log / "trace.jsonl", model)
                receipt = dict(id=row["id"], copy=0, seed=None, arm=arm, reuse=None, **out)
                write(path, receipt)
                print(i + 1, row["id"], arm, out["seconds"], out["tokens"], flush=True)
                guard(root, model, pct, trace)
            seen[query] = receipt


def preflight(folder, model, cap):
    example = dict(
        payload="Correct add so it returns the sum.",
        archive="",
        code="File math_api.py\n1|def add(x, y):\n2|    return x - y\n",
    )
    folder.mkdir(exist_ok=True, parents=True)
    out, trace = call(request(example, ""), folder / "probe.jsonl", model)
    print(out["model"], out["seconds"], parse(out["visible"], {"math_api.py": [1, 2]}), flush=True)
    guard(folder, model, cap, trace)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--model", choices=["opus"], default="opus")
    p.add_argument("--probe", action="store_true")
    p.add_argument("--retry", action="store_true")
    p.add_argument("--limit", type=int, default=76, choices=range(1, 91), metavar="PCT")
    p.add_argument("--from-index", type=int, default=0)
    p.add_argument("--until", type=int, default=167)
    args = p.parse_args()
    if args.probe:
        preflight(args.out.resolve() / "strong", args.model, args.limit)
    else:
        collect(args.out.resolve(), args.model, args.limit, args.retry, args.from_index, args.until)
