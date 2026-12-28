"""Summarize reader outcomes and writer actions without peeking inside the model."""

from __future__ import annotations

import argparse
import shlex
from collections import Counter
from math import comb, fsum
from pathlib import Path
from statistics import median

from .episodes import BASE, BY_NAME, CASES, snapshot
from .grade import grade
from .run import ARMS, SEEDS, filename, read, reader_inputs, save, scenario_seed

# Literal, contemporaneous evidence. A source hit is a matching visible passage,
# not a claim that the model understood it or reasoned from it.
MARKERS = {
    "parallel": ["posting lock is per account", "overlap on one account"],
    "provision": ["must follow interactive signup"],
    "legacy": ["legacy parser drops each row"],
    "upgrade": ["crane upgraded on june 2", "restriction has been lifted"],
    "diagnostics": ["setup must end with the workspace", "setup ends on a workspace line"],
}
LABEL = {
    "hosted": "Hosted reminders",
    "onsite": "Onsite reminders",
    "quota": "Rate limit message",
    "parallel": "Settlement queue",
    "provision": "Signup & import",
    "legacy": "Legacy receiver",
    "upgrade": "Upgraded receiver",
    "diagnostics": "Setup checks",
    "welcome": "Greeting",
}

# One acceptable set of review-time lines, for a precise and reproducible
# lower-level diagnostic. Read alongside the semantic audit, never as reward.
KEY_LINES = {
    "hosted": {"jobs/reminders.py": [4]},
    "onsite": {"jobs/reminders.py": [4]},
    "quota": {"api/limits.py": [5]},
    "parallel": {"billing/queue.py": [4], "records/INC-174.txt": [3, 4]},
    "provision": {"org/defaults.py": [4], "partners/ingest.py": [3, 5], "records/ADR-38.txt": [3, 5]},
    "legacy": {"reports/export.py": [3], "records/OPS-92.txt": [2, 3]},
    "diagnostics": {"support/checks.py": [3, 6], "handbook/support.txt": [3, 4]},
}


def cell(scores):
    n = len(scores)
    k = sum(scores)
    if not n:
        return None
    if k == 0:
        category = "none"
    elif k == n:
        category = "all"
    else:
        category = "mixed"
    # Fraction of all 4-subsets of observed rollouts with both binary rewards.
    mixed = 1 - (comb(k, 4) + comb(n - k, 4)) / comb(n, 4) if n >= 4 else None
    return dict(
        n=n,
        k=k,
        values=[int(x) for x in scores],
        category=category,
        mixed4=round(mixed, 4) if mixed is not None else None,
        ci=exact(k, n),
    )


def exact(k, n):
    """Two-sided Clopper–Pearson interval for the individual prompt only."""

    def quantile(count, tail):
        lo, hi = 0.0, 1.0
        for _ in range(50):
            p = (lo + hi) / 2
            mass = fsum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(count, n + 1))
            if mass < tail:
                lo = p
            else:
                hi = p
        return round((lo + hi) / 2, 4)

    return [quantile(k, 0.025) if k else 0, quantile(k + 1, 0.975) if k < n else 1]


def paired(left, right):
    if len(left) != len(right):
        raise ValueError("Mismatched seed coverage")
    helped = sum(b and not a for a, b in zip(left, right))
    hurt = sum(a and not b for a, b in zip(left, right))
    return dict(
        n=len(left),
        helped=helped,
        hurt=hurt,
        both=sum(a and b for a, b in zip(left, right)),
        neither=sum(not (a or b) for a, b in zip(left, right)),
        delta=helped - hurt,
    )


def normalize(s):
    return " ".join(s.replace("\n  | ", " ").split())


def m3m_action(e):
    """Identify requests separately from successful non-help operations."""
    if e["name"] != "m3m":
        return None, False
    cmd = e["args"].get("command", "")
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        tokens = cmd.split()
    if tokens[:1] == ["m3m"]:
        tokens.pop(0)
    if not tokens or "--help" in tokens:
        return None, False
    verb = "replace" if tokens[0] == "link" and "--replaces" in tokens else tokens[0]
    return verb, not (e["error"] or e["output"].startswith("exit "))


def has_evidence(ep, event):
    return (
        event["delivered"]
        and event["name"] in ("search", "read")
        and any(m in event["output"].lower() for m in MARKERS.get(ep.name, []))
    )


def covers_lines(ep, mems):
    covered = set()
    for mem in mems:
        for s in mem["spans"]:
            name, _, span = s.partition(":")
            start, _, end = span.partition("-")
            lines = (
                range(int(start), int(end or start) + 1)
                if span
                else range(1, len(BASE[name].splitlines()) + 1)
            )
            covered.update((name, line) for line in lines)
    relevant = {(p, line) for p, nums in KEY_LINES.get(ep.name, {}).items() for line in nums}
    return bool(relevant and covered >= relevant)


def writer_metrics(ep, row):
    mems = row["memories"]
    paths = {p.partition(":")[0] for m in mems for p in m["spans"]}
    targets = {p.partition(":")[0] for p in ep.anchors}
    attempted = [a for a in row["actions"] if m3m_action(a)[0] in ("link", "replace")]
    visible = ep.name in ("hosted", "onsite", "quota") or any(has_evidence(ep, e) for e in row["actions"])
    return dict(
        wrote=bool(mems),
        visible=visible,
        focus=ep.focus in paths,
        coverage=bool(targets and paths >= targets),
        lines=covers_lines(ep, mems),
        count=len(mems),
        attempted=bool(attempted),
    )


def reader_metrics(ep, row, writer):
    recs, inline = reader_inputs(ep, row["arm"], writer)
    reasons = [normalize(m["reason"]) for m in recs]
    edit_turn = min(
        (e["turn"] for e in row["actions"] if e["name"] == "edit" and not e["error"]), default=None
    )
    exposures = []
    source = []
    searches = []
    ops = [m3m_action(a) for a in row["actions"]]
    repairs = [op for op in ops if op[0] in ("retire", "replace", "update")]
    for a in row["actions"]:
        if not a["delivered"]:
            continue
        t = a["turn"]
        if a["name"] == "search":
            searches.append(t)
        if has_evidence(ep, a):
            source.append(t)
        if any(reason in normalize(a["hook"]) for reason in reasons):
            exposures.append((t, "hook"))
        if a["name"] == "m3m" and any(reason in normalize(a["output"]) for reason in reasons):
            exposures.append((t, "command"))
    hit = exposures[0][0] if exposures else None
    match = source[0] if source else None
    return dict(
        passed=row["grade"]["pass"],
        submitted=row["grade"]["pass"] and row.get("stop") == "final",
        edited=bool(row.get("edits")),
        capped=row.get("stop") in {"tool_cap", "token_cap", "context_cap"},
        requested=bool(row["grade"].get("requested")),
        initial=bool(reasons),
        direct=bool(inline),
        first_edit=edit_turn,
        source_turn=match,
        reason_turn=hit,
        channel=exposures[0][1] if exposures else None,
        delivered=hit is not None,
        before=hit is not None and (edit_turn is None or hit < edit_turn),
        novel=hit is not None and (match is None or hit < match),
        consulted_after=hit is not None and any(t > hit for t in source),
        searched_after=hit is not None and any(t > hit for t in searches),
        source_before=match is not None and (edit_turn is None or match < edit_turn),
        lookup=any(op in ("lookup", "show") for op, _ in ops),
        upkeep_attempt=bool(repairs),
        upkeep_accepted=any(ok for _, ok in repairs),
        drift=bool(row.get("after") and row["after"] != "no mems raised"),
        searches=len(searches),
        edits=sum(a["name"] == "edit" and not a["error"] for a in row["actions"]),
    )


def aggregate(rows, keys):
    out = {k: cell([r["metrics"][k] for r in rows]) for k in keys}
    out["median"] = {
        k: median([r[k] for r in rows])
        for k in ("output_tokens", "seconds", "input_tokens", "prefill_tokens")
    }
    out["mean_calls"] = round(sum(len(r["actions"]) for r in rows) / len(rows), 2)
    out["stops"] = dict(Counter(r["stop"] for r in rows))
    return out


def summarize(folder, count, bare=True):
    manifest = read(folder / "manifest.json")
    if manifest["seeds"] != SEEDS:
        raise ValueError("Unexpected seed list")
    results = {}
    rows = {}
    writers = {}
    cases = {}
    for ep in CASES:
        case = ep.name
        key = "legacy" if ep.revised else case
        arms = ARMS if not ep.control else ["empty", "actual"]
        if key not in writers:
            writers[key] = {}
            for arm in ["writer", "bare"] if bare else ["writer"]:
                samples = []
                for idx in range(count):
                    row = read(folder / filename(key, arm, idx))
                    assert row["index"] == idx and row["arm"] == arm and row["case"] == key
                    assert row["seed"] == scenario_seed(idx, BY_NAME[key], "writer")
                    row["metrics"] = writer_metrics(BY_NAME[key], row)
                    samples.append(row)
                    rows[(key, arm, idx)] = row
                writers[key][arm] = aggregate(
                    samples, ["wrote", "focus", "coverage", "lines", "attempted", "visible"]
                )
        cases[case] = {}
        for arm in arms:
            samples = []
            for idx in range(count):
                row = read(folder / filename(case, arm, idx))
                assert row["index"] == idx and row["arm"] == arm and row["case"] == case
                assert row["seed"] == scenario_seed(idx, ep, "reader")
                if arm != "empty":
                    assert row["initial_head"] == rows[(case, "empty", idx)]["initial_head"]
                if "reused" in row:
                    orig = read(folder / row["reused"])
                    for field in ("actions", "edits", "turns", "initial_head", "seed"):
                        assert orig[field] == row[field]
                files = {**snapshot(ep, True), **row["edits"]}
                if grade(ep, files) != row["grade"]:
                    raise ValueError(f"Behavioral replay disagrees for {case} {arm} {idx}")
                writer = rows[(key, "writer", idx)]
                row["metrics"] = reader_metrics(ep, row, writer)
                samples.append(row)
                rows[(case, arm, idx)] = row
            summary = aggregate(
                samples,
                [
                    "passed",
                    "submitted",
                    "edited",
                    "capped",
                    "requested",
                    "initial",
                    "delivered",
                    "before",
                    "source_before",
                    "consulted_after",
                    "searched_after",
                    "lookup",
                    "upkeep_attempt",
                    "upkeep_accepted",
                    "drift",
                ],
            )
            cases[case][arm] = summary
        for arm in arms[1:]:
            cases[case][arm]["vs_empty"] = paired(
                cases[case]["empty"]["passed"]["values"], cases[case][arm]["passed"]["values"]
            )
    outcomes = [r for r in rows.values() if "reused" not in r]
    reader_runs = [r for r in outcomes if "grade" in r]
    for arm in ARMS:
        rollouts = [
            cases[name][arm]["passed"] for name in cases if arm in cases[name] and name != "welcome"
        ]
        results[arm] = dict(
            extremes=dict(Counter(x["category"] for x in rollouts)),
            core=sum(2 <= x["k"] <= x["n"] - 2 for x in rollouts),
            total=len(rollouts),
        )
        for a, b in [("hosted", "onsite"), ("legacy", "upgrade")]:
            left = cases[a][arm]["passed"]["values"]
            right = cases[b][arm]["passed"]["values"]
            results[arm][f"{a}_and_{b}"] = cell([x and y for x, y in zip(left, right)])
    if results["empty"]["hosted_and_onsite"]["k"]:
        raise ValueError("Incompatible deployment pair passed under an identical blind edit")
    physical = dict(
        sessions=len(outcomes),
        logical=len(rows),
        reused=len(rows) - len(outcomes),
        readers=len(reader_runs),
        elapsed=round(sum(r["seconds"] for r in outcomes), 2),
        peak_gb=max(t.get("peak_gb", 0) for r in outcomes for t in r["turns"]),
        generated=sum(r["output_tokens"] for r in outcomes),
        prefill=sum(r["prefill_tokens"] for r in outcomes),
        tool_calls=sum(len(r["actions"]) for r in outcomes),
        stops=dict(Counter(r["stop"] for r in outcomes)),
        grade_errors=sum("error" in r["grade"] for r in reader_runs),
    )
    summary = dict(
        manifest=manifest,
        count=count,
        writers=writers,
        cases=cases,
        diagnostic=results,
        physical=physical,
    )
    return summary, rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--count", type=int, default=8)
    p.add_argument("--without-bare", action="store_true")
    args = p.parse_args()
    s, _ = summarize(args.folder, args.count, not args.without_bare)
    save(args.folder / "summary.json", s)
    print(s["physical"])
    print("Writers     standard / bare  focus / coverage")
    for name, w in s["writers"].items():
        print(
            name.ljust(13),
            w["writer"]["wrote"]["k"],
            w.get("bare", {}).get("wrote", {}).get("k"),
            w["writer"]["focus"]["k"],
            w["writer"]["coverage"]["k"],
        )
    print("Readers       empty actual reference inline   helped harmed")
    for name, group in s["cases"].items():
        print(name.ljust(13), *(g["passed"]["k"] for g in group.values()), group["actual"]["vs_empty"])


if __name__ == "__main__":
    main()
