"""Identify grouped reads in A and vary only study-authored operations in a fresh hook."""

import argparse
import json
import re
import shlex
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .batching import digest, result, send
from .collect import sha, write
from .design import plan
from .effects import DEST, data
from .handoff import previous
from .history import FIELDS, SCHEMA, account, archive, signoff
from .observe import MANUAL, events, routes
from .score import get, lines, table
from .workspace import CLI, setup

CANDIDATES = (SCHEMA, "README.txt", "accounts.csv")


def pfx(x):
    """Whitelist study file names. Never run or persist a shell expression from the trace."""
    if x["tool"] != "Bash":
        return []
    for part in re.split(r";|\n|&&", x["action"]):
        words = part.split()
        if words[:1] == ["cat"] and SCHEMA in words:
            files = words[1 : words.index(SCHEMA) + 1]
            if set(files) <= set(CANDIDATES):
                return files
    return []


def gather(root):
    calls = []
    for session in data("sessions"):
        k, arm = session["id"], session["arm"]
        receipt = previous(root / k / arm) / "session.json"
        assert sha(receipt) == session["session_hash"]
        ev = events(get(receipt))
        attempt = next((x for x in ev if x["attempt"]), None)
        boundary = attempt["start"] if attempt else float("inf")
        assert boundary and (attempt or not int(session["submitted"]))
        for i, x in enumerate(ev, 1):
            manual, search = routes(x)
            matched = MANUAL.findall(x["action"]) if manual else []
            prefix = pfx(x)
            calls.append(
                dict(
                    id=k,
                    arm=arm,
                    event=i,
                    early=int(x["t"] < boundary),
                    failed=int(x["failed"]),
                    clipped=int(x["truncated"]),
                    search=int(search),
                    manual="|".join(sorted({s.split()[-1] for s in matched})),
                    read=int(x["tool"] == "Read" and SCHEMA in x["action"]),
                    prefix="|".join(prefix),
                    edit=int(x["attempt"]),
                )
            )
    return calls


def mixed(calls):
    records = {
        (r["id"], int(r["event"])): r
        for r in calls
        if r["arm"] == "current" and int(r["early"]) and int(r["search"])
    }
    keys = {c["id"]: c for c in plan() if c["lapse"]}
    found = {}
    for r in map(json.loads, (DEST / "delivery.jsonl").read_text().splitlines()):
        k = r["id"]
        if k not in keys or r["arm"] != "current":
            continue
        for j, level in enumerate(keys[k]["levels"]):
            if level != "handover":
                continue
            arrivals = [e for e in r["routes"][j] if e["before"] and e["version"]]
            if arrivals:
                first = min(e["step"] for e in arrivals)
                if any(e["step"] == first and e["route"] == "search_hook" for e in arrivals):
                    act = records[k, first]
                    assert act["prefix"]
                    prefix = act["prefix"].split("|")
                    assert found.setdefault(k, prefix) == prefix
    assert len(found) == 35
    return found


def probes(w, c, field, prefix):
    def run(*args, code=0):
        x = subprocess.run(
            [shutil.which("rg"), *args],
            env=w.env,
            cwd=w.repo,
            timeout=30,
            capture_output=True,
            text=True,
        )
        assert x.returncode == code and not x.stderr
        return shlex.join(["rg", *args]), x.stdout

    raw = (w.repo / SCHEMA).read_text()
    read = "cat " + SCHEMA
    name = account(c)[0]
    key = FIELDS[c["domain"]][field].key
    ticket = signoff(c, field, 1)[2]
    assert ticket not in raw
    lines = [i for i, line in enumerate(raw.splitlines(), 1) if '"' + key + '"' in line]
    assert lines == [field + 4]
    yield "alone", read, raw, 0
    listing, listing_stdout = run("--files", "delivery")
    assert SCHEMA in listing_stdout.splitlines()
    yield "listing", listing, listing_stdout, 0
    action, stdout = run("-l", "-i", name, "worklog")
    assert stdout and all(t.startswith("worklog/") for t in stdout.splitlines())
    yield "customer", action, stdout, 0
    yield "search_first", action + "; " + read, stdout + raw, 0
    yield "read_first", read + "; " + action, raw + stdout, 0
    for label, scope in [("file", SCHEMA), ("directory", "delivery")]:
        cmd, content = run("-n", "-F", '"' + key + '"', scope)
        match = ("" if label == "file" else SCHEMA + ":") + str(lines[0]) + ":"
        assert any(row.startswith(match) for row in content.splitlines())
        yield label, cmd, content, 0
    empty, content = run("-n", "-F", ticket, SCHEMA, code=1)
    assert not content
    yield "absent", empty, content, 1
    if prefix:
        assert prefix[-1] == SCHEMA and set(prefix) <= set(CANDIDATES)
        yield (
            "prefix",
            "cat " + " ".join(prefix),
            "".join((w.repo / p).read_text() for p in prefix),
            0,
        )


def feed(w, adapter, session, cmd, response):
    assert not result_fixture(send(w, adapter, session))
    body = dict(
        cwd=str(w.repo),
        session_id=session,
        hook_event_name="PostToolUse",
        tool_name="Bash",
        tool_input={"command": cmd},
        tool_response={"stdout": response, "stderr": "", "interrupted": False},
    )
    x = subprocess.run(
        [CLI, "hook", "read", "--harness", adapter],
        cwd=w.repo,
        env=w.env,
        input=json.dumps(body),
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    if not x.stdout.strip():
        return ""
    return json.loads(x.stdout).get("hookSpecificOutput", {}).get("additionalContext", "")


def result_fixture(text):
    return "For production," in text


def subject(c, head, prefix):
    one, other = [i for i, t in enumerate(c["levels"]) if t == "handover"]
    tests = []
    with setup(c, "current", archive(c)) as w:
        assert w.head == head
        for label, cmd, output, code in probes(w, c, one, prefix):
            checks = {}
            for adapter in ("claude-code", "codex"):
                session = f"source-{c['id']}-{label}-{adapter}"
                checks[adapter] = result(c, 1, feed(w, adapter, session, cmd, output))
            tests.append(
                dict(
                    name=label,
                    command=cmd,
                    output=digest(output),
                    lines=len(output.splitlines()),
                    exit=code,
                    checks=checks,
                )
            )
    return dict(id=c["id"], head=head, field=one, other=other, trials=tests)


def main(home, base, workers, extract):
    base.mkdir(exist_ok=True, parents=True)
    path = DEST / "evidence-events.csv"
    if extract or not path.exists():
        calls = gather(home)
        print("Events", len(calls), "prefixes", len(mixed(calls)), flush=True)
        table(path, calls)
        if extract:
            return
    early = mixed(data("evidence-events"))
    heads = {s["id"]: s["head"] for s in data("sessions") if s["arm"] == "current"}
    eligible = [c for c in plan() if c["lapse"]]
    assert sha(CLI) == "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"

    def perform(c):
        k = c["id"]
        dest = base / (k + ".json")
        if not dest.exists():
            write(dest, subject(c, heads[k], early.get(k)))
        item = get(dest)
        assert item["id"] == k and item["head"] == heads[k]
        print("Checked", k, flush=True)
        return item

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(perform, eligible))
    lines(DEST / "signal-probes.jsonl", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--home", type=Path, default=Path("../runs"))
    p.add_argument("--out", type=Path, default=Path("../signals"))
    p.add_argument("--workers", type=int, choices=(1, 2), default=2)
    p.add_argument("--extract", action="store_true")
    args = p.parse_args()
    main(args.home, args.out, args.workers, args.extract)
