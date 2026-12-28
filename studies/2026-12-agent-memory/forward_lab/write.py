"""Collect paired release assessments without exposing which later edits will occur."""

import argparse
import json
import subprocess
from pathlib import Path

from field_lab.history import digest
from field_lab.run import save
from native_lab.clients import MODELS, run
from native_lab.evidence import activity, conversation, records, scrub

from .setup import ROOT, prepare, request, sample, schedule, store_digest, workspace


def version(args, model):
    files = [f"native_lab/{m}.py" for m in ("clients", "world", "tap", "evidence")]
    files += [f"field_lab/{m}.py" for m in ("checkout", "history", "run")]
    files += [
        "forward_lab/setup.py",
        "forward_lab/write.py",
        "results/field-sample.json",
        "notes/forward-plan.md",
    ]
    fingerprint = {f: digest((ROOT / f).read_bytes()) for f in files}
    fingerprint.update(
        engine=digest(args.cli.read_bytes()),
        context=digest((args.plugin / "context.md").read_bytes()),
        skill=digest((args.plugin / "skills/m3m/SKILL.md").read_bytes()),
        client=subprocess.check_output(
            ["codex" if model == "sol" else "claude", "--version"], text=True
        ).strip(),
    )
    return fingerprint


def base(out, i):
    return out / "base" / f"{i:02d}"


def folder(out, i, arm):
    return out / "writers" / f"{i:02d}" / arm


def initialize(a):
    prepare(a.source, a.cache)
    for i in sample():
        path = base(a.out, i)
        if not path.exists():
            with workspace(a, i) as w:
                w.save_store(path)
        if not (path / "rows.sqlite3").is_file():
            raise ValueError("Missing m3m store")


def collect(a, order, job, fingerprint):
    i, model, arm = job
    target = folder(a.out, i, arm)
    result = target / "result.json"
    prior = base(a.out, i)
    props = dict(
        case=i,
        model=model,
        requested=MODELS[model],
        arm=arm,
        order=order,
        prompt=request(sample()[i]["project"], arm),
        fingerprint=fingerprint,
        prior=store_digest(prior),
    )
    if result.exists():
        row = json.loads(result.read_text())
        if any(row[k] != v for k, v in props.items()) or row["saved"] != store_digest(target / "saved"):
            raise ValueError("Existing assignment changed")
        if row["overage"] or row["warnings"] or not row["unchanged"]:
            raise ValueError("Inspect existing assignment")
        return
    print("start", order, i, model, arm, flush=True)
    target.mkdir(parents=True)
    with workspace(a, i, saved=prior) as w:
        if len(w.initial) != 20:
            raise ValueError("Missing background")
        row = dict(**props, snapshot=w.info, initial=w.initial)
        save(target / "start.json", row)
        attempt = run(w, model, a.plugin, row["prompt"], target / "events.jsonl")
        save(target / "client.json", attempt)
        status = w.facts()
        row.update(
            after=records(status),
            saved=w.save_store(target / "saved"),
            unchanged=(
                w.git("rev-parse", "HEAD").strip() == w.head and not w.git("status", "--porcelain")
            ),
            seconds=attempt["seconds"],
        )
        save(target / "state.json", row)
        attempt.update(model=model, requested=MODELS[model])
        row.update(**conversation(attempt), **activity(attempt))
        save(result, scrub(row))
    print("done", order, i, model, "tools", len(row["tools"]), "output", row["output"], flush=True)
    if row["overage"] or row["warnings"] or not row["unchanged"]:
        raise RuntimeError("Inspect workspace, usage or client issue before continuing")


def common():
    p = argparse.ArgumentParser()
    for name in ("out", "source", "cli", "plugin", "cache"):
        p.add_argument("--" + name, type=lambda v: Path(v).resolve(), required=True)
    return p


def main():
    p = common()
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--model", choices=("sol", "sonnet"))
    p.add_argument("--limit", type=int)
    a = p.parse_args()
    if a.prepare:
        initialize(a)
        return
    if not a.model:
        p.error("Choose --prepare or a writer model.")
    fp = version(a, a.model)
    jobs = [(i, j) for i, j in enumerate(schedule(), 1) if j[1] == a.model]
    for order, job in jobs[: a.limit]:
        collect(a, order, job, fp)


if __name__ == "__main__":
    main()
