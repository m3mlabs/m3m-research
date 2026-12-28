"""A paired, fixed-budget diagnostic on the final two reserved seed blocks."""

from __future__ import annotations

import argparse
import random
from collections import Counter
from pathlib import Path

from .agent import MAX_CALLS
from .backend import LocalQwen, verify
from .episodes import CASES, snapshot
from .grade import grade
from .measure import paired
from .run import SEEDS, digest, filename, read, reader_inputs, record, save
from .workspace import ROOT

BLOCKS = (6, 7)


def notice(left):
    if left < 0:
        raise ValueError("Exceeded original call budget")
    if left == 0:
        return "No calls remaining. Give your answer now."
    return f"{left} tool calls remaining."


class Countdown:
    """Same calls, same evidence, plus a statement of the existing balance."""

    def __init__(self, model):
        self.model = model

    def session(self):
        return self.model.session()

    def complete(self, state, messages, tools, seed, limit):
        if messages[-1]["role"] == "tool":
            role = "reader" if any(t["function"]["name"] == "edit" for t in tools) else "writer"
            left = MAX_CALLS[role] - sum(m["role"] == "tool" for m in messages)
            # Messages are the role's private transcript. Keep earlier notices
            # in place. The public action log retains the original tool data.
            messages[-1]["content"] += "\n\n" + notice(left)
        return self.model.complete(state, messages, tools, seed, limit)


def jobs(idx):
    work = []
    for ep in CASES:
        if not ep.revised:
            work.append((ep, "writer"))
        if ep.name != "onsite":
            work.append((ep, "empty"))
        if not ep.control:
            work.append((ep, "reference"))
    random.Random(SEEDS[idx]).shuffle(work)
    return work


def comparison(original, out):
    groups = {}
    for idx in BLOCKS:
        for ep, arm in jobs(idx):
            path = filename(ep.name, arm, idx)
            rows = [read(folder / path) for folder in (original, out)]
            assert rows[0]["seed"] == rows[1]["seed"]
            assert rows[0]["initial_head"] == rows[1]["initial_head"]
            assert rows[0]["turns"][0]["input_hash"] == rows[1]["turns"][0]["input_hash"]
            if arm != "writer":
                for r in rows:
                    assert r["grade"] == grade(ep, {**snapshot(ep, True), **r["edits"]})
            group = groups.setdefault(arm, [])
            group.append(rows)
    result = {}
    for arm, pairs in groups.items():

        def metrics(r):
            status = dict(final=r["stop"] == "final", hit_tool_cap=r["stop"] == "tool_cap")
            if arm == "writer":
                status["wrote"] = bool(r["memories"])
            else:
                status.update(
                    edited=bool(r["edits"]),
                    passed=r["grade"]["pass"],
                    submitted_pass=r["grade"]["pass"] and status["final"],
                )
            return status

        def first_calls(r):
            return [(a["name"], a["args"]) for a in r["actions"] if a["turn"] == 0]

        def counts(rows):
            return dict(
                n=len(rows),
                stops=dict(Counter(r["stop"] for r in rows)),
                **{k: sum(metrics(r)[k] for r in rows) for k in metrics(rows[0])},
                seconds=round(sum(r["seconds"] for r in rows), 2),
                prefill=sum(r["prefill_tokens"] for r in rows),
                generated=sum(r["output_tokens"] for r in rows),
            )

        left, right = zip(*pairs)
        result[arm] = dict(
            same_initial_calls=sum(first_calls(a) == first_calls(b) for a, b in pairs),
            original=counts(left),
            countdown=counts(right),
            changes={
                k: paired([metrics(r)[k] for r in left], [metrics(r)[k] for r in right])
                for k in metrics(left[0])
            },
        )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original", type=Path, default=ROOT / "results/pilot")
    p.add_argument("--out", type=Path, default=ROOT / "results/countdown")
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--measure", action="store_true")
    args = p.parse_args()
    if not args.measure:
        old = read(args.original / "manifest.json")
        assert old["checkpoint"] == verify(args.model) and old["binary"] == digest([args.binary])
        files = [
            ROOT / "memory_lab" / (name + ".py")
            for name in ("run", "agent", "backend", "episodes", "workspace", "grade", "policies")
        ]
        assert old["harness"] == digest(files + list((ROOT / "templates").glob("*.txt")))
        for idx in BLOCKS:
            if not all((args.original / filename(ep.name, arm, idx)).exists() for ep, arm in jobs(idx)):
                raise RuntimeError("Complete the paired baseline first")
        manifest = dict(original=old, blocks=list(BLOCKS), intervention=digest([Path(__file__)]))
        args.out.mkdir(exist_ok=True, parents=True)
        if (args.out / "manifest.json").exists() and read(args.out / "manifest.json") != manifest:
            raise ValueError("Mismatched budget diagnostic")
        save(args.out / "manifest.json", manifest)
        model = Countdown(LocalQwen(args.model, old["effort"]))
        for idx in BLOCKS:
            for ep, arm in jobs(idx):
                records, inline = reader_inputs(ep, arm, {})
                record(args.out, model, args.binary, ep, arm, idx, records, inline)
    result = comparison(args.original, args.out)
    save(args.out / "comparison.json", result)
    print(result)


if __name__ == "__main__":
    main()
