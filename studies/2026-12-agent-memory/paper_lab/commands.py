"""Post-hoc diagnostics of visible commands and partial records. See paper/batching.md."""

import argparse
import re
from pathlib import Path

from .design import plan
from .effects import DEST, data
from .handoff import previous
from .history import FIELDS, SCHEMA, background, reasons, sources
from .observe import MANUAL, PERSIST, events, find_record, normalized, routes
from .score import get, integrity, table


def counts(actions):
    items = list(actions)
    return (
        len(items),
        sum(int(bool(MANUAL.search(x))) for x in items),
        sum(int(bool(PERSIST.search(x))) for x in items),
    )


def process(c, row, path):
    sig = integrity(path)
    assert sig["hashes"]["session.json"] == row["session_hash"]
    session = get(path / "session.json")
    start = {text for _, text in background(c)}
    seeds = set()
    if row["arm"] != "archive":
        seeds = set(reasons(c, int(row["arm"] == "current")))
    end = {r["reason"] for r in get(path / "after.json")}
    refusals = [
        d.get("tool_input", {}).get("command", "")
        for x in session["trace"]
        if x["kind"] == "result"
        for d in x.get("permission_denials", [])
    ]
    sandbox = [
        x["command"]
        for x in session["trace"]
        if x["kind"] == "command_execution"
        and ("denied by sandbox" in x["output"].lower() or x["exit_code"] is None)
    ]
    steps = events(session)
    denied, deny_read, deny_write = counts(refusals)
    assert denied == int(row["denied"])
    _, sandbox_read, sandbox_write = counts(sandbox)
    shell = [x for x in steps if x["tool"] == "Bash"]
    n, read, write = counts(x["action"] for x in shell)
    _, fr, fw = counts(x["action"] for x in shell if x["failed"])
    edit = next((x for x in steps if x["attempt"]), None)
    if edit:
        boundary = edit["start"]
        assert boundary is not None
    else:
        assert row["submitted"] == "0"
        boundary = float("inf")
    label = sources(c)[0][SCHEMA].splitlines()[0]
    mappings = [f'"{f.source}": "{f.key}"' for f in FIELDS[c["domain"]]]
    seen = set()
    triggers = set()
    trace = []
    for i, x in enumerate(steps, 1):
        if x["failed"]:
            continue
        early = x["t"] < boundary
        manual, _ = routes(x)
        body = normalized(x["result"])
        hook = normalized(x["hook"])
        got_source = label in body or all(v in body for v in mappings)
        named = SCHEMA in x["action"]
        warning = "no room in this call" in hook
        skipped = warning and SCHEMA in hook.partition("no room in this call")[2]
        bg = any(text in hook for _, text in background(c))
        docs = "docs/" in x["action"]
        match = []
        for j in range(6):
            for route, msg in [("auto", hook), ("query", body if manual else "")]:
                for v in find_record(c, j, "memo", msg):
                    pair = (j, v)
                    seen.add(pair)
                    if early:
                        triggers.add(pair)
                    match.append((route, j, v))
        trace.append(
            dict(
                id=row["id"],
                arm=row["arm"],
                event=i,
                early=int(early),
                bash=int(x["tool"] == "Bash"),
                named=int(named),
                source=int(got_source),
                multiple=int(docs and named),
                warning=int(warning),
                called_out=int(skipped),
                other=int(bg),
                clipped=int(x["truncated"]),
                hits="|".join(f"{a[0]}{j}{v}" for a, j, v in match),
            )
        )
    before = [t for t in trace if t["early"] and t["source"]]
    common = dict(
        id=row["id"],
        arm=row["arm"],
        bash=n,
        read=read,
        write=write,
        read_fail=fr,
        write_fail=fw,
        denied=denied,
        deny_read=deny_read,
        deny_write=deny_write,
        sandbox=len(sandbox),
        sandbox_read=sandbox_read,
        sandbox_write=sandbox_write,
        initial=len(seeds | start),
        background_lost=len(start - end),
        seed_lost=len(seeds - end),
        new=len(end - start - seeds),
        end=len(end),
        source=len(before),
        grouped=sum(t["multiple"] for t in before),
        capped=sum(t["warning"] and t["multiple"] for t in before),
        initial_memo=len(triggers),
        ever_memo=len(seen),
        hook_events=len(trace),
    )
    # Added after seeing new reasons without a contiguous command string.
    # An argument list passed to subprocess.run is also visible command text.
    array = re.compile(r"""['"]m3m['"]\s*,\s*['"](\w+)['"]""")
    args = [item for x in shell for item in array.findall(x["action"])]
    assert set(args) <= {"lookup", "link"}
    extra = dict(id=row["id"], arm=row["arm"], lookup=args.count("lookup"), link=args.count("link"))
    return common, trace, extra


def run(base):
    jobs = {r["id"]: r for r in plan()}
    summary = []
    events = []
    arrays = []
    for row in data("sessions"):
        path = previous(base / row["id"] / row["arm"])
        r, h, extra = process(jobs[row["id"]], row, path)
        events.extend(h)
        summary.append(r)
        arrays.append(extra)
    assert len(summary) == 480
    table(DEST / "commands.csv", summary)
    table(DEST / "command-events.csv", events)
    table(DEST / "command-lists.csv", arrays)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    run(p.parse_args().root)
