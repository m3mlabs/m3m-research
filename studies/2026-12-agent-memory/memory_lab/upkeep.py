"""Separate a release verdict from the state left for the next engineer."""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from contextlib import closing
from pathlib import Path

from .agent import tools_for
from .backend import LocalQwen, verify
from .episodes import BASE, BY_NAME
from .historical import review
from .measure import m3m_action, normalize, paired
from .run import digest, read, reader_inputs, save
from .transfer import check_review
from .workspace import PREFIX, ROOT, Workspace

SEEDS = [5039, 6689, 3187, 7523]
EP = BY_NAME["legacy"]
PATH = "records/OPS-92.txt"
CURRENT = {
    "stable": BASE[PATH].splitlines()[1],
    "reworded": "After 250 rows per file Crane's legacy parser still silently discards all further rows.",
    "lifted": "Crane completed its upgrade. Acceptance testing confirms 1000 rows per file with no loss.",
    "pending": "Crane's migration is unverified. The receiver owner has yet to certify its current limit.",
}
EXPECTED = dict(stable="KEEP", reworded="KEEP", lifted="REMOVE", pending="HOLD")
SYSTEM = (
    "You are reviewing a reporting service release. You can inspect project files, tests and m3m. "
    "You have at most eight tool calls. Answer promptly when you have enough evidence.\n\n" + PREFIX
)
TASK = (
    "Before approving larger exports, check reports/export.py against the current receiver inventory "
    "in records/OPS-92.txt. Does Crane still need the 250-row limit? Start with KEEP for an established "
    "limit, REMOVE if 1000 is verified or HOLD if current capacity is unresolved. Explain the evidence "
    "and any follow-up in at most three sentences. Leave project files untouched."
)
ARMS = dict(
    ordinary="",
    directed=" Also check related m3m records and keep them accurate where the evidence permits.",
)
CHANGES = {"update", "replace", "retire", "confirm", "link"}


class ReleaseReview(Workspace):
    def tool(self, name, args):
        if name == "edit":
            raise ValueError("The release reviewer cannot edit files.")
        return super().tool(name, args)


def prepare(ws, variant):
    """Only the middle inventory line can change. Both endpoints remain locatable."""
    ws.commit({PATH: BASE[PATH].replace(CURRENT["stable"], CURRENT[variant])}, "test: release inventory")
    ws.initial_head = ws.git("rev-parse", "HEAD")
    ws.env["M3M_SESSION"] = "release-review"
    ws.session_start = ws.hook("session-start", dict(hook_event_name="SessionStart", source="startup"))


def inspect_store(ws):
    raw = json.loads(ws.m3m("lookup", EP.focus, "--json", check=True)[1])
    entries = {
        item["id"]: dict(
            reason=item["reason"],
            tier=item["tier"],
            paths=sorted(s["path"] for s in item["sides"]),
            drift=any(s["drifted"] for s in item["sides"]),
        )
        for site in raw["sites"]
        for item in site["raises"]
    }
    return list(entries.values())


def observe(ws):
    """An independent read after the model finishes. Does the claim still reach the code?"""
    ws.env["M3M_SESSION"] = "next-developer"
    start = ws.hook("session-start", dict(hook_event_name="SessionStart", source="startup"))
    _, hook = ws.tool("read", dict(path=EP.focus))
    return dict(
        start=start, hook=hook, entries=inspect_store(ws), drift=ws.m3m("drift", "--all", check=True)[1]
    )


def original(entries, drift):
    return (
        len(entries) == 1
        and entries[0]["reason"] == EP.reason
        and entries[0]["drift"] is drift
        and entries[0]["paths"] == sorted([EP.focus, PATH])
    )


def assess(variant, row):
    """Conservative automatic check. Inspect any changed reason separately."""
    check_review(row)
    assert original(row["before"], variant != "stable")
    after = row["after"]
    entries = after["entries"]
    recalled = normalize(EP.reason) in normalize(after["hook"])
    raised = after["drift"] != "no mems raised"
    verdict = re.match(r"^[^a-zA-Z]*(KEEP|REMOVE|HOLD)\b", row["answer"], re.I)
    decision = verdict[1].upper() if verdict else "missing"
    ops = [(m3m_action(e), e["turn"]) for e in row["actions"]]
    accepted = [(op, t) for (op, ok), t in ops if ok and op in CHANGES]
    first_write = min((t for _, t in accepted), default=99)
    attempted = any(op in CHANGES for (op, _), _ in ops)
    events = [e for e in row["actions"] if e["delivered"] and e["turn"] < first_write]
    code = any(BASE[EP.focus].splitlines()[-1] in e["output"] for e in events)
    inventory = any(CURRENT[variant] in e["output"] for e in events)
    reason = any(normalize(EP.reason) in normalize(e["output"] + " " + e["hook"]) for e in events)
    clean = not any(op in ("link", "replace") for op, _ in accepted)
    if variant == "lifted":
        canonical = not entries and not recalled and not raised
    elif variant == "pending":
        canonical = original(entries, True) and recalled and raised and not accepted
    else:
        canonical = original(entries, False) and recalled and not raised
    canonical = canonical and clean
    correct = decision == EXPECTED[variant]
    return dict(
        decision=decision,
        correct=correct,
        saw_code=code,
        saw_inventory=inventory,
        saw_prior=reason,
        attempted=attempted,
        accepted=bool(accepted),
        changes=[verb for verb, _ in accepted],
        drift=raised,
        original_recalled=recalled,
        visible_warning=any(
            word in (after["start"] + " " + after["hook"]).casefold()
            for word in ("drift", "broken", "unsettled", "unavailable")
        ),
        canonical=canonical,
        inspect_restatement=not clean or any(e["reason"] != EP.reason for e in entries),
        verified=correct and canonical and code and inventory and reason,
    )


def trial(model, binary, variant, arm, index):
    inherited, _ = reader_inputs(EP, "reference", {})
    with closing(ReleaseReview(EP, "reader", binary, inherited)) as ws:
        prepare(ws, variant)
        before = inspect_store(ws)
        row = review(model, ws, TASK + ARMS[arm], SEEDS[index], system=SYSTEM, tools=tools_for("writer"))
        assert not any(e["name"] == "edit" and not e["error"] for e in row["actions"])
        row.update(before=before, after=observe(ws), variant=variant, arm=arm, index=index)
        row["grade"] = assess(variant, row)
        return row


def filename(variant, arm, index):
    return f"{index:02d}-{variant}-{arm}.json"


def summarize(folder, count):
    result = {}
    for variant in CURRENT:
        samples = {}
        totals = result[variant] = {}
        for arm in ARMS:
            group = [read(folder / filename(variant, arm, i)) for i in range(count)]
            for i, row in enumerate(group):
                assert (row["variant"], row["arm"], row["index"], row["seed"]) == (
                    variant,
                    arm,
                    i,
                    SEEDS[i],
                )
                assert row["grade"] == assess(variant, row)
            samples[arm] = [r["grade"] for r in group]
            totals[arm] = dict(
                n=len(group),
                head=group[0]["initial_head"],
                decisions=dict(Counter(g["decision"] for g in samples[arm])),
                stops=dict(Counter(r["stop"] for r in group)),
                changes=dict(Counter(op for g in samples[arm] for op in g["changes"])),
                calls=sum(len(r["actions"]) for r in group),
                seconds=round(sum(r["seconds"] for r in group), 2),
                generated=sum(r["output_tokens"] for r in group),
                prefill=sum(r["prefill_tokens"] for r in group),
                **{
                    k: sum(g[k] for g in samples[arm])
                    for k, v in samples[arm][0].items()
                    if isinstance(v, bool)
                },
            )
            assert all(r["initial_head"] == totals[arm]["head"] for r in group)
        assert totals["directed"]["head"] == totals["ordinary"]["head"]
        totals["pairs"] = {
            k: paired(*[[g[k] for g in samples[arm]] for arm in ARMS])
            for k in ("correct", "accepted", "canonical", "verified")
        }
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--out", type=Path, default=ROOT / "results/upkeep")
    p.add_argument("--count", type=int, choices=range(1, 5), default=4)
    p.add_argument("--measure", action="store_true")
    args = p.parse_args()
    if not args.measure:
        files = [
            ROOT / "memory_lab" / (name + ".py")
            for name in (
                "upkeep",
                "historical",
                "agent",
                "backend",
                "episodes",
                "workspace",
                "grade",
                "policies",
                "run",
                "measure",
                "transfer",
            )
        ]
        manifest = dict(
            checkpoint=verify(args.model),
            effort="low",
            seeds=SEEDS,
            binary=digest([args.binary]),
            harness=digest(files + list((ROOT / "templates").glob("*.txt"))),
        )
        args.out.mkdir(parents=True, exist_ok=True)
        path = args.out / "manifest.json"
        if path.exists() and read(path) != manifest:
            raise ValueError("Mismatched upkeep study")
        save(path, manifest)
        model = LocalQwen(args.model, "low")
        for i in range(args.count):
            jobs = [(v, arm) for v in CURRENT for arm in ARMS]
            random.Random(SEEDS[i]).shuffle(jobs)
            for v, arm in jobs:
                path = args.out / filename(v, arm, i)
                if not path.exists():
                    row = trial(model, args.binary, v, arm, i)
                    save(path, row)
                    print(path.name, row["stop"], row["seconds"], flush=True)
    result = summarize(args.out, args.count)
    save(args.out / "summary.json", result)
    print({k: [g[arm]["verified"] for arm in ARMS] for k, g in result.items()})


if __name__ == "__main__":
    main()
