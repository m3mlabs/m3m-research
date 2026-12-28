"""Run a fixed queue under existing subscription limits without opening the grader."""

import argparse
import hashlib
import json
import time
from pathlib import Path

from native_lab.clients import MODELS, run
from native_lab.evidence import records

from .budget import guard, usage
from .design import ROOT, plan
from .history import archive, briefing
from .workspace import CLI, PLUGIN, materials, setup, snapshot


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint():
    paths = [
        *(ROOT / "paper_lab").glob("*.py"),
        *(ROOT / "native_lab").glob("*.py"),
        ROOT / "paper/schedule.json",
        PLUGIN / "context.md",
        PLUGIN / "skills/m3m/SKILL.md",
        CLI,
    ]
    return {
        str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else "plugin/" + p.name: sha(p) for p in paths
    }


def write(path, entry):
    value = json.dumps(entry, ensure_ascii=False, allow_nan=False) + "\n"
    with path.with_suffix(".pending").open("x") as out:
        out.write(value)
    if path.exists():
        raise RuntimeError("Would overwrite")
    path.with_suffix(".pending").rename(path)


def valid(data, model):
    if data["rc"] or not data["hooks"]:
        return False
    if MODELS[model].startswith("gpt-"):
        return any(x["kind"] == "turn.completed" for x in data["trace"])
    return any(x["kind"] == "result" and not x.get("is_error") for x in data["trace"])


def receipt(path, model, limit, w, prompt, extra):
    path.mkdir(parents=True, exist_ok=False)
    write(
        path / "request.json",
        dict(t=time.time(), model=model, client=MODELS[model], prompt=prompt, head=w.head, **extra),
    )
    data = run(w, model, PLUGIN, prompt, path / "trace.jsonl")
    write(path / "session.json", data)
    files = snapshot(w)
    write(path / "source.json", files)
    write(path / "after.json", records(w.facts()))
    if not valid(data, model):
        raise RuntimeError(f"Check {path} for technical interruption")
    stats = dict(
        seconds=data["seconds"],
        hook_count=len(data["hooks"]),
        tokens=usage(data["trace"]),
        hashes={p.name: sha(p) for p in path.glob("*.json*")},
    )
    write(path / "complete.json", stats)
    print(
        path.parent.parent.name,
        path.parent.name,
        path.name,
        stats["seconds"],
        stats["tokens"],
        flush=True,
    )
    guard(path.parents[2], model, limit, data["trace"])


def completed(path):
    receipts = list(path.glob("try*/complete.json"))
    if len(receipts) > 1:
        raise RuntimeError("Ambiguous completion")
    return len(receipts) == 1


def allocate(path, retry):
    attempts = list(path.glob("try*"))
    if attempts and not retry:
        raise RuntimeError(f"Review interruption at {path}")
    return path / f"try{len(attempts):02d}"


def collect(folder, model, queue, retry, limit):
    folder.mkdir(exist_ok=True, parents=True)
    checks = {r["id"]: r["digest"] for r in json.loads((ROOT / "paper/controls.json").read_text())}
    build = fingerprint()
    for c in queue:
        home = folder / c["id"]
        pending = [a for a in c["arms"] if not completed(home / a)]
        if not pending:
            continue
        for past in home.glob("*/try*/request.json"):
            if json.loads(past.read_text())["model"] != model:
                raise RuntimeError("A started history cannot change model")
        guard(folder, model, limit)
        docs = archive(c)
        prompt, hits, _ = briefing(c, docs)
        seal = materials(c, docs, prompt)
        if checks[c["id"]] != seal:
            raise RuntimeError("Inputs changed after validation")
        for arm in pending:
            path = allocate(home / arm, retry)
            with setup(c, arm, docs) as w:
                for past in home.glob("*/try*/request.json"):
                    if json.loads(past.read_text())["head"] != w.head:
                        raise RuntimeError("Checkout difference")
                receipt(
                    path,
                    model,
                    limit,
                    w,
                    prompt,
                    dict(id=c["id"], arm=arm, seal=seal, hits=hits, build=build),
                )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=list(MODELS), required=True)
    p.add_argument("--assigned", choices=["astra", "opus"])
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--first-block", type=int, default=0)
    p.add_argument("--stop-block", type=int, default=12)
    p.add_argument("--ids", nargs="*")
    p.add_argument("--retry", action="store_true")
    p.add_argument("--limit", type=int, default=75, choices=range(1, 91), metavar="PCT")
    args = p.parse_args()
    assigned = args.assigned or args.model
    cases = [
        c
        for c in plan()
        if c["model"] == assigned
        and args.first_block <= c["block"] < args.stop_block
        and (not args.ids or c["id"] in args.ids)
    ]
    if not cases:
        raise ValueError("Empty queue")
    collect(args.out.resolve(), args.model, cases, args.retry, args.limit)


if __name__ == "__main__":
    main()
