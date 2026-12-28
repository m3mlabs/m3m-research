"""Check saved action order and expose the costs and limits behind each cell."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from .agent import MAX_CALLS, MAX_NEW
from .audit import attach
from .episodes import BY_NAME, snapshot
from .grade import smoke
from .measure import cell, m3m_action, normalize, paired, summarize
from .run import ARMS, read, reader_inputs, save
from .workspace import SKILL

DEPLOYMENT = ["hosted", "onsite"]
OTHER = ["quota", "parallel", "provision", "legacy", "upgrade", "diagnostics"]
SCOPES = dict(deployment=DEPLOYMENT, other=OTHER, searchable=OTHER[1:], control=["welcome"])
COSTS = ("seconds", "prefill_tokens", "output_tokens", "calls")


def check_trace(row, writer, cap):
    """Replay public observations against the code as it stood at that turn."""
    ep = BY_NAME[row["case"]]
    reader = "grade" in row
    role = "reader" if reader else "writer"
    files = snapshot(ep, reader)
    original = files.copy()
    actions = row["actions"]
    turns = row["turns"]
    assert len(actions) <= MAX_CALLS[role] and turns
    assert sum(t["generated"] for t in turns) == row["output_tokens"] <= MAX_NEW
    assert sum(t["prefill"] for t in turns) == row["prefill_tokens"]
    assert sum(t["prompt"] for t in turns) == row["input_tokens"]
    for t in turns:
        assert t["generated"] <= 1400
        if t["finish"] == "context_cap":
            assert t["prefill"] == t["generated"] == 0 and t["prompt"] > cap
        else:
            assert t["prompt"] == t["prefill"] <= cap
    last = -1
    for e in actions:
        i = e["turn"]
        assert last <= i < len(turns) and turns[i]["finish"] == "stop"
        assert e["delivered"] == (i + 1 < len(turns) and turns[i + 1]["prefill"] > 0)
        last = i
        if e["error"]:
            continue
        name, args = e["name"], e["args"]
        if name == "read":
            path = args["path"]
            expected = (
                SKILL
                if path == "m3m/SKILL.md"
                else path
                + "\n"
                + "\n".join(f"{j} {line}" for j, line in enumerate(files[path].splitlines(), 1))
            )
            assert e["output"] == expected
        elif name == "search":
            term = args["query"].casefold()
            hits = []
            for path, body in sorted(files.items()):
                for j, line in enumerate(body.splitlines(), 1):
                    if term in line.casefold() or term in path.casefold():
                        hits.append(f"{path}:{j}: {line}")
            assert e["output"] == ("\n".join(hits[:50]) or "No matches.")
        elif name == "test":
            assert e["output"] == smoke(files)
        elif name == "edit":
            assert reader and args["path"].endswith(".py")
            path = args["path"]
            assert files[path].count(args["old"]) == 1
            files[path] = files[path].replace(args["old"], args["new"])
        elif name != "m3m":
            raise ValueError("Unexpected successful action")
    if reader:
        assert row["edits"] == {p: b for p, b in files.items() if original[p] != b}
        inherited, inline = reader_inputs(ep, row["arm"], writer)
        assert row["inline"] == inline
        assert not any(normalize(m["reason"]) in normalize(row["session_start"]) for m in inherited)
        if row["arm"] == "actual":
            assert bool(row.get("reused")) == bool(not inherited)
    else:
        assert files == original


def flatten(rows, cap):
    out = []
    for (case, arm, idx), r in rows.items():
        writer = rows["legacy" if case == "upgrade" else case, "writer", idx]
        check_trace(r, writer, cap)
        acts = r["actions"]
        ops = [m3m_action(e) for e in acts]
        labels = r.get("audit", {})
        tool_errors = sum(a["error"] or a["output"].startswith("exit ") for a in acts)
        dims = dict(
            case=case,
            arm=arm,
            block=idx + 1,
            seed=r["seed"],
            session_copy=r.get("reused", ""),
            input_hash=r["turns"][0]["input_hash"],
            stop=r["stop"],
            final=r["stop"] == "final",
            calls=len(acts),
            errors=tool_errors,
            peak_prompt=max(t["prompt"] for t in r["turns"]),
            prefill_tokens=r["prefill_tokens"],
            input_tokens=r["input_tokens"],
            output_tokens=r["output_tokens"],
            seconds=r["seconds"],
            read_skill=any(a["args"].get("path") == "m3m/SKILL.md" and a["delivered"] for a in acts),
            m3m_calls=sum(a["name"] == "m3m" for a in acts),
            m3m_help=sum(a["name"] == "m3m" and "--help" in a["args"].get("command", "") for a in acts),
            linked=any(verb == "link" and ok for verb, ok in ops),
            confirmed=any(verb == "confirm" and ok for verb, ok in ops),
            **r["metrics"],
        )
        if "grade" in r:
            grade = r["grade"]
            dims.update(
                edited=bool(r["edits"]),
                guard=grade.get("guard"),
                smoke_checked=any(
                    a["name"] == "test"
                    and not a["error"]
                    and any(b["name"] == "edit" and not b["error"] and j < i for j, b in enumerate(acts))
                    for i, a in enumerate(acts)
                ),
                complete_pass=dims["final"] and grade["pass"],
                changed_but_broke_guard=bool(grade.get("requested") and grade.get("guard") is False),
                reason_before_edit=dims["before"] and dims["first_edit"] is not None,
                early_source=dims["source_before"] and dims["first_edit"] is not None,
                inherited_quality=writer.get("audit", {}).get("complete") if arm == "actual" else None,
            )
        else:
            dims.update(
                {
                    "audit_" + k: labels.get(k)
                    for k in ("true", "actionable", "useful", "grounded", "extra", "complete")
                }
            )
        out.append(dims)
    return out


def mean_cost(rows):
    return {k: round(mean(r[k] for r in rows), 3) for k in COSTS}


def costs(rows):
    successes = sum(r["passed"] for r in rows)
    return dict(
        n=len(rows),
        successes=successes,
        mean=mean_cost(rows),
        per_pass={k: round(sum(r[k] for r in rows) / successes, 3) if successes else None for k in COSTS},
    )


def contrast(before, after):
    """Report both directions, plus cost on matched successes and on every attempt."""
    left = {(r["case"], r["block"]): r for r in before}
    right = {(r["case"], r["block"]): r for r in after}
    if left.keys() != right.keys() or len(left) != len(before) or len(right) != len(after):
        raise ValueError("Unmatched case or seed")
    assert all(left[k]["seed"] == right[k]["seed"] for k in left)
    changes = paired([r["passed"] for r in left.values()], [right[k]["passed"] for k in left])

    def delta(pairs):
        if not pairs:
            return None
        return {c: round(mean(right[k][c] - left[k][c] for k in pairs), 3) for c in COSTS}

    both = [k for k in left if left[k]["passed"] and right[k]["passed"]]
    return dict(**changes, mean_change=delta(list(left)), both_pass_change=delta(both))


def features(items, keys):
    return {k: sum(bool(r[k]) for r in items) for k in keys}


def analyze(flat):
    physical = [r for r in flat if not r["session_copy"]]
    readers = [r for r in physical if "passed" in r]
    out = dict(
        physical=dict(
            n=len(physical),
            readers=len(readers),
            tools=sum(r["calls"] for r in physical),
            tool_errors=sum(r["errors"] for r in physical),
            stops=dict(Counter(r["stop"] for r in physical)),
            reader_stops={
                stop: dict(
                    n=len(group), **features(group, ["edited", "passed", "requested", "smoke_checked"])
                )
                for stop in sorted({r["stop"] for r in readers})
                for group in [[r for r in readers if r["stop"] == stop]]
            },
        ),
        scopes={},
        writers={},
        training={},
    )
    for scope, cases in SCOPES.items():
        g = out["scopes"][scope] = {}
        base = [r for r in flat if r["case"] in cases and r["arm"] == "empty"]
        for arm in ARMS:
            samples = [r for r in flat if r["case"] in cases and r["arm"] == arm]
            if not samples:
                continue
            g[arm] = dict(
                **costs(samples),
                vs_empty=contrast(base, samples),
                **features(
                    samples,
                    [
                        "requested",
                        "changed_but_broke_guard",
                        "final",
                        "complete_pass",
                        "edited",
                        "smoke_checked",
                        "initial",
                        "delivered",
                        "reason_before_edit",
                        "early_source",
                        "lookup",
                        "consulted_after",
                        "searched_after",
                        "linked",
                        "upkeep_attempt",
                        "upkeep_accepted",
                        "confirmed",
                        "drift",
                    ],
                ),
                stops=dict(Counter(r["stop"] for r in samples)),
                first_delivery=dict(Counter(r["channel"] for r in samples if r["channel"])),
                passed_with_delivery=sum(r["delivered"] and r["passed"] for r in samples),
                passed_after_prior_reason=sum(r["reason_before_edit"] and r["passed"] for r in samples),
                no_edit_after_delivery=sum(r["delivered"] and not r["edited"] for r in samples),
                direct_source_first=sum(
                    r["delivered"]
                    and r["source_turn"] is not None
                    and r["source_turn"] < r["reason_turn"]
                    for r in samples
                ),
                concurrent_source=sum(
                    r["delivered"] and r["source_turn"] == r["reason_turn"] for r in samples
                ),
            )
    for arm in ("writer", "bare"):
        samples = [r for r in flat if r["case"] != "welcome" and r["arm"] == arm]
        out["writers"][arm] = dict(
            n=len(samples),
            cost=mean_cost(samples),
            **features(
                samples,
                [
                    "final",
                    "visible",
                    "attempted",
                    "wrote",
                    "focus",
                    "coverage",
                    "lines",
                    "read_skill",
                    "audit_true",
                    "audit_useful",
                    "audit_grounded",
                    "audit_actionable",
                    "audit_complete",
                    "audit_extra",
                ],
            ),
            visible_no_write=sum(r["visible"] and not r["wrote"] for r in samples),
            saw_and_wrote=sum(r["visible"] and r["wrote"] for r in samples),
            stops=dict(Counter(r["stop"] for r in samples)),
        )
    # Opportunities for binary within-input ranking. Never treat a changing
    # writer's artifacts as multiple draws under one reader state.
    for arm in ("empty", "reference", "inline", "writer", "bare"):
        groups = defaultdict(list)
        for r in flat:
            if r["case"] != "welcome" and r["arm"] == arm:
                groups[r["case"], r["input_hash"]].append(r)
        metric = "wrote" if arm in ("writer", "bare") else "passed"
        cells = [(k, cell([r[metric] for r in values])) for (k, _), values in groups.items()]
        eligible = [c for _, c in cells if c["mixed4"] is not None]
        out["training"][arm] = dict(
            metric=metric,
            initial_prompts=len(groups),
            distribution=dict(Counter(c["category"] for _, c in cells)),
            mixed=[k for k, c in cells if c["category"] == "mixed"],
            core=[k for k, c in cells if 2 <= c["k"] <= c["n"] - 2],
            four_subset_fraction=round(mean(c["mixed4"] for c in eligible), 4) if eligible else None,
        )
    return out


def export(folder, summary, rows):
    flat = flatten(rows, summary["manifest"]["full_prefill_cap"])
    analysis = analyze(flat)
    assert analysis["physical"]["n"] == summary["physical"]["sessions"]
    save(folder / "evidence.json", analysis)
    with (folder / "rollouts.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for row in flat for k in row)), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(flat)
    return analysis


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--count", type=int, default=8)
    p.add_argument("--labels", type=Path, required=True)
    args = p.parse_args()
    summary, rows = summarize(args.folder, args.count)
    attach(rows, read(args.labels))
    print(export(args.folder, summary, rows)["physical"])


if __name__ == "__main__":
    main()
