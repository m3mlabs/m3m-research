"""Trace documentary markers before the first write in field episodes."""

import argparse
import hashlib
import re
from collections import Counter
from pathlib import Path

from .effects import DEST, RATES, cost, data, lines_of
from .gate import allowed_command
from .handoff import previous
from .observe import events, normalized, routes
from .packets import tag
from .score import get, integrity, lines, table
from .statistics import contrast

ORIGIN = {
    "content-review": "dossiers",
    "exposure-review": "exposure-docs",
    "path-review": "path-docs",
    "inspection": "inspection-docs",
}


def markers(parent, source):
    nums = [int(n) for n in re.findall(r"\bB([0-9]+)\b", source["evidence"])]
    if source["support"] != "code":
        return []
    path = parent / ORIGIN[source["census"]] / (source["number"].zfill(3) + ".json")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"]
    d = get(path)
    assert (d["id"], d["earlier"]) == (source["id"], source["earlier"])
    before = [normalized(s) for s in d["documents"]["B"]]
    counts = Counter(before)
    assert nums
    return [before[n - 1] for n in nums if len(before[n - 1]) >= 16 and counts[before[n - 1]] == 1]


def denial(item):
    text = item["tool_input"].get("command", "")
    if item["tool_name"] != "Bash":
        return dict(group=item["tool_name"], compound=False, valid=False, cli=[], git=[])
    v = text.strip().split()
    op = v[0] if v else ""
    allowed = ("m3m", "ls", "git", "cat", "find", "wc", "grep", "rg", "pwd")
    return dict(
        group=op if op in allowed else "other_shell",
        compound=bool(re.search(r"[;&|\n<>]", text)),
        valid=allowed_command(text),
        cli=sorted(
            set(
                re.findall(
                    r"\bm3m\s+(lookup|link|update|show|status|retire|confirm|review|drift)\b", text
                )
            )
        ),
        git=sorted(set(re.findall(r"\bgit\s+(log|show|status|diff)\b", text))),
    )


def examine(session, job, arm):
    rows = events(session)
    edit = next(e for e in rows if e["tool"] in ("Edit", "Write", "MultiEdit", "NotebookEdit"))
    ordinary = []
    tool_counts = Counter()
    for i, r in enumerate(rows, 1):
        kind = r["tool"]
        tool_counts[kind] += 1
        if r["truncated"]:
            tool_counts["clipped_" + kind] += 1
        if r["failed"]:
            tool_counts["failed_" + kind] += 1
            continue
        if r["t"] < edit["start"]:
            manual, _ = routes(r)
            ordinary.append(
                (
                    i,
                    kind,
                    r["action"],
                    normalized(r["result"]) if not manual else "",
                    r["start"],
                    r["t"],
                )
            )
    denied = [
        denial(e)
        for t in session["trace"]
        if t["kind"] == "result"
        for e in t.get("permission_denials") or []
    ]
    return ordinary, dict(id=job, arm=arm, calls=tool_counts, denied=denied)


def scan(signs, seq, brief, deliveries, rev):
    title, test, lines = signs
    pattern = re.compile(r"\b" + re.escape(test) + r"\b")

    def lookup(content):
        return dict(
            title=int(bool(title) and title in content),
            test=int(pattern.search(content) is not None),
            line=int(any(line in content for line in lines)),
        )

    start = lookup(normalized(brief))
    ordinary = [lookup(text) for _, _, _, text, _, _ in seq]
    taken = [
        r for r in deliveries if r["before"] and r["route"] != "archive_reference" and r["full"]
    ]
    full = [r["step"] for r in taken]
    named = [i for i, _, act, _, _, _ in seq if pattern.search(act)]
    viewed = [
        i for i, kind, act, _, _, _ in seq if kind == "Read" and "worklog/" + rev + ".txt" in act
    ]
    times = {i: (start, stop) for i, _, _, _, start, stop in seq}
    seen_before = [
        j for j in named if times[j][0] is not None and any(times[i][1] < times[j][0] for i in full)
    ]
    hit = {k: [s[0] for r, s in zip(ordinary, seq) if r[k]] for k in start}
    hashes = [i for i, _, _, text, _, _ in seq if rev in text]
    return dict(
        title_valid=int(bool(title)),
        eligible_lines=len(lines),
        first_hash=min(hashes, default=0),
        first_doc=min(viewed, default=0),
        first_m3m=min(full, default=0),
        action_test=min(named, default=0),
        action_after=min(seen_before, default=0),
        **{"prompt_" + k: v for k, v in start.items()},
        **{"first_" + k: min(items, default=0) for k, items in hit.items()},
    )


def signs(row, text, folder):
    matched = re.fullmatch(
        r"Release ([a-f0-9]+) addressed “(.*)”\. Check the historical regression (.*?) before changing that behavior\. Verify whether it still applies to the current code\.",
        text,
    )
    assert matched is not None
    title = normalized(matched[2])
    test = matched[3].rsplit("::", 1)[-1]
    assert (test.startswith("test") or test == "runTest") and len(test) > 6
    return title if len(title) >= 16 else "", test, markers(folder, row)


def record(parent):
    runs = data("field-repairs")
    groups = {(r["id"], r["arm"]): r for r in runs}
    sources = {(r["id"], r["earlier"]): r for r in data("inspection-pairs") if int(r["field"])}
    events = {(r["id"], r["arm"]): r["events"] for r in lines_of("field-delivery")}
    chain = {(r["id"], r["earlier"]): r for r in data("field-chain")}
    assert set(chain) == set(sources)
    out = []
    metadata = []
    terms = {}
    for job in lines_of("field"):
        k = job["id"]
        brief = get(parent / "portfolios" / k / "request.json")["prompt"]
        assert tag(brief) == job["prompt"]
        for arm in ("inherited", "reset") if job["count"] else ("reset",):
            path = previous(parent / "field" / k / arm)
            rec = integrity(path)
            runsig = groups[k, arm]
            assert rec["hashes"]["session.json"] == runsig["session_hash"]
            seq, specs = examine(get(path / "session.json"), k, arm)
            metadata.append(specs)
            assert sum(n for x, n in specs["calls"].items() if x.startswith("clipped_")) == int(
                runsig["truncated"]
            )
            assert len(specs["denied"]) == int(runsig["denied"])
            if arm == "inherited":
                text = {tag(p["reason"]): p["reason"] for p in get(path / "prior.json")}
                assert len(text) == job["count"]
                for p in job["notes"]:
                    pair = k, p["id"]
                    terms[pair] = signs(sources[pair], text[p["pointer"]], parent)
            for p in job["notes"]:
                pair = k, p["id"]
                ch = chain[pair]
                deliveries = [e for e in events[k, arm] if e["prior"] == p["id"]]
                results = scan(terms[pair], seq, brief, deliveries, p["commit"])
                assert bool(results["first_m3m"]) == (
                    arm == "inherited" and bool(int(ch["prior_full"]))
                )
                out.append(
                    dict(
                        id=k,
                        arm=arm,
                        earlier=p["id"],
                        precision=ch["precision"],
                        support=ch["support"],
                        **results,
                    )
                )
    assert (len(out), len(metadata)) == (1228, 113)
    table(DEST / "field-markers.csv", out)
    lines(DEST / "field-operations.jsonl", metadata)
    costs = []
    for scenario in RATES:
        pairs = [
            (cost(r, scenario), cost(groups[r["id"], "reset"], scenario))
            for r in runs
            if r["arm"] == "inherited"
        ]
        costs.append(dict(scenario=scenario, **contrast(pairs, bounded=False)))
    table(DEST / "field-costs.csv", costs)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--root", type=Path, required=True)
    record(args.parse_args().root.resolve())
