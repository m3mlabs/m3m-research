"""Present dated Bash events to m3m in local, isolated workspaces. No agent calls."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.report_reads import BINARY, CLIENTS, P, cases, commands, read
from review.upkeep_frame import anchors, sha

from .display import match
from .neighborhood import digest, point
from .renew import maintain, place
from .report_lookups import initialize
from .score import lines


def run_hook(w, cli, client, session, command=None, value=None):
    assert all(
        Path(w.home[k]).is_relative_to(w.repo.parent)
        for k in ("M3M_STORE", "XDG_DATA_HOME", "HOME")
    )
    event = dict(cwd=str(w.repo), session_id=session)
    if command is None:
        verb = "session-start"
        event.update(hook_event_name="SessionStart", source="startup")
    else:
        verb = "read"
        event.update(
            hook_event_name="PostToolUse",
            tool_name="Bash",
            tool_input={"command": command},
            tool_response={"stdout": value, "stderr": "", "interrupted": False},
        )
    out = subprocess.run(
        [cli, "hook", verb, "--harness", client],
        cwd=w.repo,
        env=w.home,
        input=json.dumps(event).encode(),
        capture_output=True,
        check=True,
        timeout=60,
    ).stdout
    if not command or not out.strip():
        return out.decode()
    return json.loads(out).get("hookSpecificOutput", {}).get("additionalContext", "")


def evidence(text, statement):
    core, _, tail = statement.partition(" Original decision in ")
    assert tail and core
    by_name = {"whole": statement, "core": core, "start": core[:25], "rev": tail}
    exact, added = match(text, by_name)
    present = set(exact + added)
    return dict(
        chars=len(text),
        bytes=len(text.encode()),
        digest=sha(text),
        recovered="whole" in present,
        adjusted="whole" in added,
        core="core" in present,
        partial=bool(present and "whole" not in present),
        suggests="m3m lookup " in text,
        summary="not shown." in text,
    )


def check_range(call, path, span, key, reason):
    a, b = span
    result = call("lookup", f"{path}:{a}-{b}")
    assert result["path"] == path and result["schema_version"] == 6
    local = [x for t in result["sites"] for x in t["raises"]]
    items = local + result["elsewhere"]
    if not items:
        return []
    (record,) = items
    assert record["id"] == key and record["tier"] == "confirmed" and record["reason"] == reason
    (side,) = record["sides"]
    return [int(bool(local)), side["resolution"], int(bool(side.get("drifted")))]


def capture(record, cli, n, path, reason, p, arm):
    w, key, call = record
    point(w, p["rev"])
    doc = place(w, p["rev"], path)
    assert len(doc) == p["lines"]
    body = (w.repo / path).read_bytes().decode()
    parts = body.split("\n")
    lines_in_file = [s + "\n" for s in parts[:-1]]
    if parts[-1]:
        lines_in_file.append(parts[-1])
    assert "".join(lines_in_file) == body and len(lines_in_file) == len(doc)
    first = check_range(call, path, p["ranges"][0], key, reason)
    control = p["distant"]
    sample = dict(
        body=sha(body),
        query=first,
        far=check_range(call, path, control, key, reason) if control else None,
    )
    for client in CLIENTS:
        readings = {}
        for name, ranges in (
            ("full", [None]),
            ("local", p["ranges"]),
            ("control", [control] if control else []),
        ):
            if not ranges:
                continue
            sess = f"linked-{n}-{arm}-{client}-{p['index']}-{name}"
            intro = run_hook(w, cli, client, sess)
            assert not evidence(intro, reason)["recovered"]
            series = []
            for span in ranges:
                if span is None:
                    cmd = "cat " + path
                    output = body
                else:
                    a, b = span
                    k = str(a) if a == b else f"{a},{b}"
                    cmd = f"sed -n '{k}p' {path}"
                    output = "".join(lines_in_file[a - 1 : b])
                    assert output
                item = run_hook(w, cli, client, sess, cmd, output)
                series.append(
                    dict(
                        sent=sha(output), input_bytes=len(output.encode()), **evidence(item, reason)
                    )
                )
            readings[name] = series
        sample[client] = readings
    return sample


def history(root, repo, cli, t, d, plan, seq, reason):
    old = initialize(root / "original", repo, t, reason, cli)
    uses = {"base": old}
    visits = []
    for p in seq:
        i = p["index"]
        event = d["events"][i - 1]
        assert event["prev"] == p["rev"]
        readings = {k: capture(uses[k], cli, t["n"], t["path"], reason, p, k) for k in p["matched"]}
        visits.append(dict(index=i, rev=p["rev"], distant=p["distant"], reads=readings))
        if p["writes"]:
            if "new" not in uses:
                uses["new"] = initialize(root / "maintained", repo, t, reason, cli)
            w, key, call = uses["new"]
            rev = event["rev"]
            point(w, rev)
            key, how, count = maintain(call, w, key, reason, rev, t["path"], plan[i])
            assert how == p["op"] and count == p["writes"]
            uses["new"] = w, key, call
        if i % 40 == 0:
            print("Visited", i, "of", len(seq), flush=True)
    return dict(n=t["n"], cli=BINARY, reason=t["reason"], visits=visits)


def run(root, cli, test):
    assert digest(cli) == BINARY
    plans = list(cases())
    messages = {t["n"]: s for t, s, _ in anchors()}
    repos = {k: r for k, r, _ in repositories(RAW)}
    total = sum(commands(p) for _, _, _, seq in plans for p in seq)
    print("Planned", total, flush=True)
    done = 0
    records = []
    for t, d, plan, seq in plans:
        n = t["n"]
        assert t["reason"] == sha(messages[n])
        if test and n not in (100, 465):
            continue
        destination = root / "questions/channels/reads" / (str(n) + ".jsonl")
        if test or not destination.is_file():
            with tempfile.TemporaryDirectory(prefix="ordinary-hooks-") as scratch:
                r = history(
                    Path(scratch).resolve(), repos[t["project"]], cli, t, d, plan, seq, messages[n]
                )
            if test:
                assert r["visits"]
                for p, row in zip(seq, r["visits"]):
                    for arm, item in row["reads"].items():
                        assert item["query"] == p["matched"][arm][1]
                print("Tested", n, "visits", len(seq))
                continue
            lines(destination, [r])
        (r,) = read(destination)
        assert r["n"] == n and r["cli"] == BINARY and r["reason"] == t["reason"]
        assert len(r["visits"]) == len(seq)
        records.append(r)
        done += sum(map(commands, seq))
        print("Completed", done, "of", total, "after", len(records), "histories", flush=True)
    if not test:
        assert done == total
        lines(P / "report-reads.jsonl", records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--test", action="store_true")
    a = p.parse_args()
    run(a.root, a.cli.resolve(), a.test)
