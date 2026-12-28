"""Run only the listed, public historical reviews. No answer keys are sent to the clients."""

import argparse
import json
import subprocess
from pathlib import Path

from native_lab.clients import MODELS, run
from native_lab.evidence import activity, conversation, records, scrub

from .cases import prompt, schedule
from .checkout import review
from .history import digest


def stamp(cli, plugin):
    root = Path(__file__).resolve().parents[1]
    files = ["field_lab/" + f + ".py" for f in ("cases", "history", "checkout", "run")]
    files += ["native_lab/" + f + ".py" for f in ("world", "tap", "clients", "evidence")]
    files.append("notes/field-plan.md")
    digests = {f: digest((root / f).read_bytes()) for f in files}
    digests.update(
        engine=digest(cli.read_bytes()),
        context=digest((plugin / "context.md").read_bytes()),
        skill=digest((plugin / "skills/m3m/SKILL.md").read_bytes()),
    )
    return digests


def save(path, row):
    with path.open("x") as f:
        json.dump(row, f, sort_keys=True, ensure_ascii=False)
        f.write("\n")


def run_one(args, job, order, fingerprint):
    key, task, arm = job
    model = args.model
    folder = args.out / f"{args.phase}-{args.repeat}" / model / f"{key}-{task}-{arm}"
    output = folder / "result.json"
    if output.exists():
        old = json.loads(output.read_text())
        if old["fingerprint"] != fingerprint or not old["unchanged"] or old["overage"]:
            raise ValueError("Check previous session before resuming")
        return
    folder.mkdir(parents=True)
    print("start", model, order, flush=True)
    with review(args.cli, args.source, args.cache, key, task, arm) as w:
        row = dict(
            model=model,
            requested=MODELS[model],
            key=key,
            task=task,
            arm=arm,
            phase=args.phase,
            repeat=args.repeat,
            order=order,
            prompt=prompt(key),
            snapshot=w.info,
            head=w.head,
            initial=w.at_start,
            fingerprint=fingerprint,
        )
        save(folder / "start.json", row)
        # No observer lookup in the later checkout before the reviewer opens its session.
        attempt = run(w, model, args.plugin, row["prompt"], folder / "events.jsonl")
        save(folder / "client.json", attempt)
        row.update(unchanged=w.unchanged(), after=records(w.facts()), seconds=attempt["seconds"])
        save(folder / "state.json", row)
        attempt.update(model=model, requested=MODELS[model])
        row.update(**conversation(attempt), **activity(attempt))
        save(output, scrub(row))
    print("finished", model, order, "tools", len(row["tools"]), "output", row["output"], flush=True)
    if row["overage"] or row["warnings"] or not row["unchanged"] or not row["tools"]:
        raise RuntimeError("Check overage, warnings, workspace and tool log before continuing")


def main():
    p = argparse.ArgumentParser()
    for name in ["out", "cli", "plugin", "source", "cache"]:
        p.add_argument("--" + name, type=lambda s: Path(s).resolve(), required=True)
    p.add_argument("--phase", default="reader", choices=["reader", "pointer", "writer"])
    p.add_argument("--model", choices=["sol", "sonnet"], required=True)
    p.add_argument("--repeat", type=int, default=0)
    p.add_argument("--count", type=int)
    p.add_argument("--only", nargs="+", help="Optional history/task selection, e.g. worker/proposal")
    args = p.parse_args()
    jobs = schedule(args.model, args.phase, args.repeat)
    if args.only and not set(args.only).issubset({f"{k}/{task}" for k, task, _ in jobs}):
        p.error("unknown history or patch")
    fingerprint = stamp(args.cli, args.plugin)
    client = "codex" if args.model == "sol" else "claude"
    fingerprint["client"] = subprocess.check_output([client, "--version"], text=True).strip()
    for order, job in enumerate(jobs[: args.count], 1):
        if not args.only or "/".join(job[:2]) in args.only:
            run_one(args, job, order, fingerprint)


if __name__ == "__main__":
    main()
