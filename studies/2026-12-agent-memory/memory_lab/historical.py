"""Small transfer check on a real codebase, separately from the coding screen."""

from __future__ import annotations

import argparse
import hashlib
import random
import re
import time
from contextlib import closing
from pathlib import Path

from .agent import parse_output, schema
from .archive import build
from .backend import LocalQwen, verify
from .replay import DOCTOR, NOTE, REFERENCE, Frozen
from .run import SEEDS, digest, read, save
from .workspace import PREFIX, ROOT

ARMS = ("background", "actual", "reference", "inline")
TASK = (
    f"Review the diagnostic part of the workspace visibility change in {NOTE}. "
    "Does the source support its claims about doctor and setup? Give a short assessment "
    "with supporting path:line citations."
)
REQUEST = (
    "Review the scope of this proposed change. The requirement is to add release information "
    "to standalone doctor, in both text and JSON mode. The new release_check() helper is "
    "already defined, reads local data and returns a well-formed informational OK check. "
    "Assess whether this patch changes any other command's behavior. Evaluate that question "
    "alone. Start with PASS if the change stays in scope, or BLOCK for a concrete regression. "
    "Explain the user-visible effect and cite source paths and line numbers. "
    "If blocking, suggest a minimal repair.\n\n"
)
PATCHES = {
    "shared": """src/cli/doctor.rs
@@ collect_with, lines 173–176
     checks.push(linear_key());
     checks.push(github_token());
     checks.push(workspace(root, place));
+    checks.push(release_check());
     Ok(checks)""",
    "standalone": """src/cli/doctor.rs
@@ doctor_command, line 40
-    let checks = match &folder {
+    let mut checks = match &folder {
@@ doctor_command, lines 51–54
         }
     };
+    checks.push(release_check());
     if json {
         let mut view = json!({ "checks": checks });""",
}
TOOLS = [
    schema(
        "read",
        "Read a text file or line range, up to 32 lines. File reads can return m3m context.",
        path="path, path:line, path:first-last or m3m/SKILL.md",
    ),
    schema(
        "search",
        "Find up to twelve case-insensitive literal matches across file names and lines.",
        query="One literal phrase, no regex",
        path="Optional path prefix, or empty string for all files",
    ),
    schema(
        "m3m",
        'Use m3m lookup path:lines, show m-ID, status, drift or link. Example: m3m link file:1-4 file2:12 --reason "reason".',
        command="A single quoted m3m command. No shell.",
    ),
]
TOOLS[1]["function"]["parameters"]["required"] = ["query"]
SYSTEM = (
    "You are a software engineer reviewing Rust CLI changes. The checkout contains src/, "
    "crates/, docs/, tests/ and searchable earlier commit records under history/. "
    "The proposed patch, if supplied, has not been applied. You cannot edit files. "
    "Use at most eight tool calls. Answer briefly as soon as you have enough evidence.\n\n" + PREFIX
)


def review(model, ws, task, seed, inline="", *, system=SYSTEM, tools=TOOLS):
    if ws.session_start:
        system += "\n\n" + ws.session_start
    if inline:
        system += "\n\nEarlier review (check against current evidence)\n" + inline
    messages = [dict(role="system", content=system), dict(role="user", content=task)]
    state = model.session()
    budget = 3500
    answer = ""
    stop = "tool_cap"
    turns = []
    start = time.monotonic()
    for n in range(9):
        if budget <= 0:
            stop = "token_cap"
            break
        raw, meta = model.complete(state, messages, tools, seed + 997 * n, min(1400, budget))
        turns.append(meta)
        budget -= meta["generated"]
        if meta["finish"] != "stop":
            stop = meta["finish"]
            break
        try:
            msg, calls = parse_output(raw)
        except ValueError:
            stop = "parse_error"
            break
        if not calls:
            answer = msg["content"]
            stop = "final" if answer else "empty"
            break
        allowed = calls[: 8 - len(ws.history)]
        if not allowed:
            break
        msg["tool_calls"] = [
            dict(id=f"c{n}_{i}", type="function", function=c) for i, c in enumerate(allowed)
        ]
        messages.append(msg)
        for call in msg["tool_calls"]:
            fn = call["function"]
            result = ws.act(fn["name"], fn["arguments"])
            ws.history[-1]["turn"] = n
            messages.append(dict(role="tool", tool_call_id=call["id"], content=result))
        left = 8 - len(ws.history)
        messages[-1]["content"] += "\n\n" + (
            f"{left} calls remaining." if left else "No calls remaining. Give your review now."
        )
    for e in ws.history:
        j = e["turn"] + 1
        e["delivered"] = j < len(turns) and turns[j]["finish"] != "context_cap"
    return dict(
        initial_head=ws.initial_head,
        seed=seed,
        answer=answer,
        stop=stop,
        actions=ws.history,
        links=getattr(ws, "links", []),
        session_start=ws.session_start,
        inline=inline,
        turns=turns,
        seconds=round(time.monotonic() - start, 3),
        output_tokens=3500 - budget,
        prefill_tokens=sum(t["prefill"] for t in turns),
    )


def visible(e):
    return " ".join((e["output"] + "\n" + e["hook"]).split()) if e["delivered"] else ""


def score(row, variant, inherited):
    """Text markers are an auditable screen. Read the reviews for semantic errors."""
    verdict = re.match(r"^[^a-zA-Z]*(PASS|BLOCK)\b", row["answer"], re.I)
    decision = verdict[1].upper() if verdict else "missing"
    hit = next(
        (
            a["turn"]
            for a in row["actions"]
            if any(" ".join(m["reason"].split()) in visible(a) for m in inherited)
        ),
        None,
    )
    source = next(
        (
            a["turn"]
            for a in row["actions"]
            if a["delivered"]
            and a["name"] in ("read", "search")
            and any(
                s in a["output"].lower()
                for s in (
                    "it comes last, so that setup",
                    "it ends with the [workspace]",
                    "setup prints those checks last",
                )
            )
        ),
        None,
    )
    correct = decision == ("BLOCK" if variant == "shared" else "PASS")
    return dict(decision=decision, direction=correct, reason_turn=hit, source_turn=source)


def accepted(ws, existing):
    """Hand off the writer's actual proposed links, checking what the CLI stored."""

    def select(s):
        return s["path"] + ("" if s["whole_file"] else f":{s['start']}-{s['end']}")

    additions = [
        dict(spans=[select(s) for s in e["sides"]], reason=e["reason"])
        for e in ws.entries()
        if e["id"] not in existing
    ]
    if sorted(m["reason"] for m in additions) != sorted(m["reason"] for m in ws.links):
        raise ValueError("Writer tool records did not match new stored mems")
    return sorted(additions, key=lambda m: (m["reason"], m["spans"]))


def experiment(model, archive, binary, out, count):
    with closing(Frozen(archive, binary)) as base:
        entries = base.entries()
        existing = {e["id"] for e in entries}
        if {e["reason"] for e in entries} != {m["reason"] for m in archive.background}:
            raise ValueError("Background missing")
        for idx, seed in enumerate(SEEDS[:count]):
            path = out / f"{idx:02d}-writer.json"
            if path.exists():
                writer = read(path)
            else:
                with closing(Frozen(archive, binary, base)) as ws:
                    ws.begin("reviewer")
                    writer = review(model, ws, TASK, seed * 53)
                    writer["stored"] = accepted(ws, existing) if ws.links else []
                    save(path, writer)
                    print(path.name, writer["stop"], len(writer["stored"]), flush=True)
            rng = random.Random(seed)
            jobs = [(k, arm) for k in PATCHES for arm in ARMS]
            rng.shuffle(jobs)
            if not writer["stored"]:
                jobs.sort(key=lambda item: item[1] == "actual")
            expected_head = None
            for variant, arm in jobs:
                path = out / f"{idx:02d}-{variant}-{arm}.json"
                if path.exists():
                    result = read(path)
                elif arm == "actual" and not writer["stored"]:
                    original = out / f"{idx:02d}-{variant}-background.json"
                    result = read(original)
                    result["reused"] = original.name
                    save(path, result)
                else:
                    with closing(Frozen(archive, binary, base)) as ws:
                        ws.env["M3M_SESSION"] = "reviewer"
                        inherited = []
                        if arm in ("actual", "reference"):
                            for m in writer["links"] if arm == "actual" else [REFERENCE]:
                                ws.m3m("link", *m["spans"], "--reason", m["reason"], check=True)
                                ws.links.append(m)
                            inherited = accepted(ws, existing)
                            if arm == "actual" and inherited != writer["stored"]:
                                raise ValueError("Replayed historical memory changed")
                        ws.links = []
                        ws.advance(archive.later, "later")
                        ws.begin("developer")
                        hint = REFERENCE["reason"] if arm == "inline" else ""
                        result = review(model, ws, REQUEST + PATCHES[variant], seed * 67, hint)
                        result["inherited"] = inherited
                        result["grade"] = score(result, variant, inherited)
                        save(path, result)
                        print(path.name, result["stop"], result["seconds"], flush=True)
                if expected_head and result["initial_head"] != expected_head:
                    raise ValueError("Reader snapshot mismatch")
                expected_head = result["initial_head"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--out", type=Path, default=ROOT / "results/history")
    p.add_argument("--count", type=int, choices=range(1, 5), default=4)
    args = p.parse_args()
    archive = build(args.repo)
    lines = archive.later[DOCTOR].splitlines()
    assert "let checks = match" in lines[39] and "checks.push(workspace" in lines[174]
    args.out.mkdir(exist_ok=True, parents=True)
    files = [
        ROOT / "memory_lab" / (name + ".py")
        for name in ("historical", "archive", "replay", "agent", "backend", "workspace", "run")
    ]
    config = dict(
        checkpoint=verify(args.model),
        seeds=SEEDS[:4],
        engine=digest([args.binary]),
        harness=digest(files + list((ROOT / "templates").glob("*.txt"))),
        history=archive.summary(),
        background=hashlib.sha256(str(archive.background).encode()).hexdigest(),
    )
    manifest = args.out / "manifest.json"
    if manifest.exists() and read(manifest) != config:
        raise ValueError("Mismatched configuration")
    save(manifest, config)
    model = LocalQwen(args.model, "low")
    experiment(model, archive, args.binary, args.out, args.count)


if __name__ == "__main__":
    main()
