"""M. Convert actual tool responses to route, timing, source-comment and handoff evidence."""

import argparse
import re
from collections import Counter
from pathlib import Path

from native_lab.evidence import hook_event
from replay_lab.session import present
from replay_lab.sources import RAW

from .effects import DEST, data, lines_of
from .handoff import previous
from .observe import normalized, routes
from .packets import clean, tag
from .score import get, integrity, lines, table
from .ticket_prepare import REQUEST, SEPARATOR, THREAD, mask
from .ticket_run import ordered, separate, ungutter

EDIT = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
CLI = re.compile(r"^m3m\s+(lookup|show|status)\b")


def materials(parent, job, info, audit):
    k = job["id"]
    repo = parent / "tickets-ready" / k / "repo"
    request, discussion = ((repo / n).read_bytes().decode() for n in (REQUEST, THREAD))
    assert tag(request) == job["issue"] and tag(discussion) == job["discussion"]
    assert info["digest"] == job["raw_discussion"]
    expanded = request + SEPARATOR + discussion
    assert tag(expanded) == job["expanded"]
    events = get(RAW / "events" / (job["project"].replace("/", "__") + ".json"))[k]
    by_url = {
        r["url"]: r for r in events if r["kind"] == "issue_comment" and r["at"] < job["opened"]
    }
    assert set(by_url) == set(info["urls"])
    docs = {url: normalized(mask(clean(by_url[url]["body"]))) for url in info["urls"]}
    assert all(docs.values())
    original = clean("\n".join(present(by_url[url]) for url in docs))
    assert tag(original) == info["digest"] and mask(original) == discussion
    note = get(parent / "real/triage" / (k + ".author.json"))["note"]
    assert tag(note) == job["note"]
    positions = {key: i for i, key in enumerate(docs, 1)}
    return dict(
        request=request,
        discussion=discussion,
        expanded=expanded,
        comments=docs,
        target=positions.get(audit["target_ref"]),
        proposal=positions.get(audit["proposal"]),
        note=normalized(note),
    )


def match_range(read, body):
    body = body.replace("\r\n", "\n")
    all_lines = body.split("\n")
    first, count = read["first"], read["count"]
    if not (isinstance(first, int) and isinstance(count, int) and count > 0 and first >= 0):
        return None
    i = max(first - 1, 0)
    snippet = "\n".join(all_lines[i : i + count])
    # Readers vary in how they count the terminal newline. Never accept on length alone.
    for variant in (snippet, snippet.rstrip("\n"), snippet + "\n", body):
        if len(variant) == read["chars"] and tag(variant) == read["digest"]:
            return variant
    return None


def returned(note, text):
    if not note or not text:
        return ""
    candidate = normalized(ungutter(text))
    if note in candidate:
        return "whole"
    if len(note) >= 48 and any(note[j : j + 48] in candidate for j in range(len(note) - 47)):
        return "part"
    return ""


def primary(row, text, packet):
    body = normalized(text)
    if not body:
        return
    if normalized(packet["request"]) in body:
        row["issue"] = True
    if normalized(packet["discussion"]) in body:
        row["thread"] = True
    for i, (url, comment) in enumerate(packet["comments"].items(), 1):
        if url in body:
            if comment in body:
                row.setdefault("whole", []).append(i)
            elif len(comment) >= 48 and comment[:48] in body:
                row.setdefault("part", []).append(i)
            else:
                row.setdefault("header", []).append(i)


def trace(raw, log, packet, arm, edited):
    calls = {
        b["id"]: (turn["t"], b["name"], b["input"])
        for turn in raw["trace"]
        if turn["kind"] == "response"
        for b in turn["visible"]
        if b["type"] == "tool_use"
    }
    attempted = [t for t, tool, _ in calls.values() if tool in EDIT]
    mark = min(attempted) if attempted else (None if edited else float("inf"))
    reads = {r["id"]: r for r in log}
    assert len(reads) == len(log)
    returned_ids = set()
    timeline = []
    for step, h in enumerate(sorted(raw["hooks"], key=lambda h: h["t"])):
        if h["event"] not in ("SessionStart", "PostToolUse", "PostToolUseFailure"):
            continue
        key = h.get("tool_use_id")
        if key is not None:
            returned_ids.add(key)
        event = hook_event(dict(h, tool_name=h.get("tool_name", "SessionStart")))
        name = event["tool"]
        before = h["t"] < mark if mark is not None else None
        row = dict(step=step, tool=name, before=before)
        timeline.append(row)
        if h["event"] == "PostToolUseFailure":
            row["failed"] = True
            continue
        if h.get("rc"):
            row["hook_error"] = True
        if event["truncated"]:
            row["clipped"] = True
        manual, search = routes(event)
        if search:
            row["search"] = True
        if name == "Bash" and event["action"].startswith(("git show", "git log")):
            row["history"] = True
        if event["hook"]:
            row["hook"] = True
        if value := returned(packet["note"], event["hook"]):
            row["automatic"] = value
        content = event["result"]
        if manual:
            if value := returned(packet["note"], content):
                row["explicit"] = value
            continue
        if name not in ("Read", "Grep", "Glob", "Bash"):
            continue
        if name == "Read":
            path = calls.get(key, (None, None, {}))[2].get("file_path", "")
            for f in (REQUEST, THREAD):
                if path == f or path.endswith("/" + f):
                    row["file"] = Path(f).name
            if key in reads:
                obs = reads[key]
                f = obs["file"]
                assert f in ("request.txt", "discussion.txt")
                assert row.get("file", f) == f
                row.update(file=f, range_sha=obs["digest"], range_chars=obs["chars"])
                source = (
                    packet["discussion"]
                    if f == "discussion.txt"
                    else packet["expanded" if arm == "source" else "request"]
                )
                measured = match_range(obs, source)
                row["verified"] = measured is not None
                if measured is not None:
                    content = measured
        row.update(ordinary_sha=tag(content), ordinary_chars=len(content))
        primary(row, content, packet)
    verbs = Counter()
    for _, kind, args in calls.values():
        if kind == "Bash" and (m := CLI.match(args.get("command", "").strip())):
            verbs[m[1]] += 1
    return dict(
        edit_attempts=len(attempted),
        timing=mark is not None,
        returns=timeline,
        meter=len(log),
        unmatched=len(set(reads) - returned_ids),
        calls=len(calls),
        no_return=len(set(calls) - returned_ids),
        explicit_attempts=dict(verbs),
    )


def check_one(job, expected, packet, arm, place, *, has_link=None):
    record = integrity(place)
    req = get(place / "request.json")
    assert req["id"] == job["id"] and req["treatment"] == arm
    assert req["prompt"] == job["prompt"] and req["head"] == expected[arm]
    prior = get(place / "prior.json")
    assert len(prior) == int(arm == "summary" if has_link is None else has_link)
    if prior:
        assert tag(prior[0]["reason"]) == job["note"]
        assert {s["path"] for s in prior[0]["spans"]} == {REQUEST}
    session = get(place / "session.json")
    source = get(place / "source.json")
    reads = get(place / "reads.json")["reads"]
    edited = bool(source["changes"])
    timing = trace(session, reads, packet, arm, edited)
    (init,) = (t for t in session["trace"] if t["kind"] == "init")
    denied = sum(
        len(t.get("permission_denials") or []) for t in session["trace"] if t["kind"] == "result"
    )
    assert record["seconds"] == session["seconds"]
    h = record["hashes"]
    return dict(
        id=job["id"],
        arm=arm,
        project=job["project"],
        model=init["model"],
        client=init["claude_code_version"],
        session=h["session.json"],
        submission=h["source.json"],
        request=h["request.json"],
        ranges=h["reads.json"],
        head=req["head"],
        attempt=place.name,
        edited=edited,
        denied=denied,
        seconds=record["seconds"],
        **record["tokens"],
        target=packet["target"],
        proposal=packet["proposal"],
        **timing,
    )


def observations(parent):
    commentary = {row["id"]: row for row in lines_of("triage")}
    dispositions = {row["id"]: row for row in data("thread-judgments")}
    audit = []
    for job, expected in zip(ordered(), lines_of("ticket-hooks"), strict=True):
        k = job["id"]
        assert expected["id"] == k
        packet = materials(parent, job, commentary[k], dispositions[k])
        for a in separate(job):
            path = previous(parent / "tickets" / k / a)
            if path:
                audit.append(check_one(job, expected, packet, a, path))
    return audit


def extract(parent):
    from .real import population
    from .ticket_grade import checks, checks_for

    recs = observations(parent)
    items = population()
    probes = checks()
    grades = []
    for raw in recs:
        k, arm = raw["id"], raw["arm"]
        path = previous(parent / "tickets" / k / arm)
        result = checks_for(path, parent, items[k], probes.get(k))
        grades.append(
            dict(id=k, arm=arm, session=raw["session"], source_sha=raw["submission"], **result)
        )
    lines(DEST / "ticket-returns.jsonl", recs)
    table(DEST / "ticket-repairs.csv", grades)
    print("Sealed graded assignments", len(grades))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["audit", "extract"])
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    if a.phase == "audit":
        rr = observations(a.root.resolve())
        print(
            "Sessions",
            len(rr),
            "meter",
            sum(x["meter"] for x in rr),
            "checksum matches",
            sum(bool(e.get("verified")) for x in rr for e in x["returns"]),
        )
    else:
        extract(a.root.resolve())
