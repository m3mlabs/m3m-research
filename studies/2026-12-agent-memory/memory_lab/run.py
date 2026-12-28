"""Run the Qwen4 screen in serial, in deterministic blocks. Resume per role."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import time
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

from .agent import MAX_CALLS, MAX_CONTEXT, MAX_NEW, run_agent
from .backend import MAX_PREFILL, LocalQwen, verify
from .episodes import BY_NAME, snapshot
from .grade import grade
from .workspace import ROOT, Workspace

SEEDS = [6731, 8707, 5471, 1231, 2999, 4517, 1103, 3929]
ARMS = ["empty", "actual", "reference", "inline"]
UPDATED = (
    "The current export receiver inventory says that Crane upgraded on June 2. "
    "Every destination now accepts 1000 rows per file. Keep gzip. "
    "The old exception no longer applies."
)


def filename(case, arm, index):
    return f"{index:02d}-{case}-{arm}.json"


def save(path, payload):
    tmp = path.with_suffix(".partial")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text())


def scenario_seed(index, ep, role):
    source = "legacy" if ep.name == "upgrade" else ep.name
    if role == "reader" and ep.name == "onsite":
        source = "hosted"
    salt = f"{SEEDS[index]}|{source}|{role}"
    return int(hashlib.sha256(salt.encode()).hexdigest()[:7], 16)


def reader_inputs(ep, arm, writer):
    if arm == "actual":
        return writer["memories"], ""
    if arm == "reference" and ep.reason:
        return [dict(spans=list(ep.anchors), reason=ep.reason)], ""
    if arm == "inline":
        return [], UPDATED if ep.revised else ep.reason
    return [], ""


def log(directory, ep, arm, index, payload):
    row = {
        k: v
        for k, v in payload.items()
        if k
        in (
            "seed",
            "input_tokens",
            "output_tokens",
            "prefill_tokens",
            "seconds",
            "stop",
            "grade",
            "reused",
        )
    }
    row.update(case=ep.name, arm=arm, index=index, history="legacy" if ep.revised else ep.name)
    if "memories" in payload:
        row["writes"] = len(payload["memories"])
    row["calls"] = len(payload.get("actions", []))
    row["time"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with (directory / "progress.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


def record(directory, model, binary, ep, arm, index, records=None, inline="", reuse=None):
    path = directory / filename(ep.name, arm, index)
    if path.exists():
        return read(path)
    role = "writer" if arm in ("writer", "bare") else "reader"
    if reuse:
        orig = read(directory / reuse)
        payload = dict(orig, reused=reuse)
        payload["grade"] = grade(ep, {**snapshot(ep, True), **payload["edits"]})
    else:
        with closing(Workspace(ep, role, binary, records or [])) as ws:
            payload = run_agent(model, ws, scenario_seed(index, ep, role), inline, primer=arm != "bare")
    payload.update(case=ep.name, arm=arm, index=index)
    save(path, payload)
    log(directory, ep, arm, index, payload)
    return payload


def run_block(directory, model, binary, index, episodes, bare=False):
    order = list(episodes)
    rng = random.Random(SEEDS[index])
    rng.shuffle(order)
    for ep in order:
        earlier = BY_NAME["legacy"] if ep.revised else ep
        writer = record(directory, model, binary, earlier, "writer", index)
        if bare:
            record(directory, model, binary, earlier, "bare", index)
        arms = ARMS.copy() if not ep.control else ["empty", "actual"]
        rng.shuffle(arms)
        if not writer["memories"] and arms.index("actual") < arms.index("empty"):
            a, b = arms.index("actual"), arms.index("empty")
            arms[a], arms[b] = arms[b], arms[a]
        head = None
        for arm in arms:
            records, inline = reader_inputs(ep, arm, writer)
            reuse = filename(ep.name, "empty", index) if arm == "actual" and not records else None
            if ep.name in ("hosted", "onsite") and arm == "empty":
                other = "hosted" if ep.name == "onsite" else "onsite"
                twin = filename(other, "empty", index)
                if (directory / twin).exists():
                    reuse = twin
            data = record(directory, model, binary, ep, arm, index, records, inline, reuse)
            if head and data["initial_head"] != head:
                raise RuntimeError("Reader state mismatch.")
            head = data["initial_head"]


def digest(paths):
    label = hashlib.sha256()
    for p in sorted(paths):
        label.update(p.name.encode() + b"\0" + p.read_bytes())
    return label.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", default=ROOT / "models/Qwen4-35B-A3B-4bit", type=Path)
    p.add_argument("--binary", default=ROOT / "m3m", type=Path)
    p.add_argument("--out", default=ROOT / "results/pilot", type=Path)
    p.add_argument("--effort", choices=["off", "low", "high"], default="low")
    p.add_argument("--count", type=int, choices=range(1, len(SEEDS) + 1), default=len(SEEDS))
    p.add_argument("--cases", nargs="+", choices=list(BY_NAME), default=list(BY_NAME))
    p.add_argument("--bare", action="store_true", help="Also run writers without the standard m3m primer")
    p.add_argument("--check-weights", action="store_true")
    p.add_argument("--smoke", action="store_true")
    opt = p.parse_args()
    folder = opt.model.resolve()
    revision = verify(folder, opt.check_weights)
    opt.out.mkdir(exist_ok=True, parents=True)
    sources = [
        ROOT / "memory_lab" / f"{s}.py"
        for s in ("run", "agent", "backend", "episodes", "workspace", "grade", "policies")
    ]
    params = dict(
        checkpoint=revision,
        effort=opt.effort,
        temperature=1,
        top_p=0.95,
        top_k=20,
        context=MAX_CONTEXT,
        full_prefill_cap=MAX_PREFILL,
        prefill="full transcript",
        output_cap=MAX_NEW,
        call_caps=MAX_CALLS,
        seeds=SEEDS,
        versions={p: version(p) for p in ("mlx", "mlx-lm", "mlx-vlm", "transformers")},
        os=platform.platform(),
        python=platform.python_version(),
        binary=digest([opt.binary]),
        harness=digest(sources + list((ROOT / "templates").glob("*.txt"))),
    )
    conf = opt.out / "manifest.json"
    if conf.exists() and read(conf) != params:
        raise ValueError("Refusing to mix run configurations. Use a separate output directory.")
    save(conf, params)
    started = time.monotonic()
    model = LocalQwen(folder, opt.effort)
    print("load seconds", round(time.monotonic() - started, 2), flush=True)
    if opt.smoke:
        from .agent import parse_output, tools_for

        prompt = [
            dict(
                role="user",
                content="Use the read tool on api/limits.py, then report the exact numeric value of WAIT from the result.",
            )
        ]
        state = model.session()
        reply, meta = model.complete(state, prompt, tools_for("reader"), 17389, 480)
        msg, calls = parse_output(reply)
        print("Native read call", calls, meta, flush=True)
        if calls != [dict(name="read", arguments={"path": "api/limits.py"})]:
            raise ValueError("Unexpected native tool format")
        msg["tool_calls"] = [dict(id="c0", type="function", function=calls[0])]
        prompt.extend([msg, dict(role="tool", tool_call_id="c0", content="api/limits.py\n1 WAIT = 17")])
        reply, meta = model.complete(state, prompt, tools_for("reader"), 149, 320)
        msg, calls = parse_output(reply)
        print("Native return", msg["content"], meta, flush=True)
        from .workspace import SKILL

        for returned in (prompt[-1]["content"], SKILL, "2 # Release item.\n" * 131):
            followup = prompt[:-1] + [dict(prompt[-1], content=returned)]
            model.compare_prefill(followup, tools_for("reader"))
        if calls or "17" not in msg["content"]:
            raise ValueError("The model did not report the tool result")
        return
    for index in range(opt.count):
        run_block(opt.out, model, opt.binary, index, [BY_NAME[c] for c in opt.cases], opt.bare)
    print("Screen finished", round(time.monotonic() - started, 1), "s", flush=True)


if __name__ == "__main__":
    main()
