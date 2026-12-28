"""Reconstruct M allocation and delivery paths without source text or participant traces."""

import csv
import io
import re
from collections import Counter
from random import Random

from decisions import calibration, constant, digest
from threads import check
from verify import records, rows

ARMS = ("archive", "summary", "source")
TEXT = (
    "issue",
    "file",
    "whole_issue",
    "separate",
    "discussion",
    "thread",
    "target",
    "part_target",
    "proposal",
    "handoff",
    "part_note",
    "auto",
    "search_hook",
    "read_hook",
    "manual",
    "start",
    "partial",
    "history",
    "search",
)
LEVELS = ("resolved", "double", "unclear", "disagree")


def emit_table(filename, seq, write):
    out = io.StringIO()
    names = list(dict.fromkeys(k for row in seq for k in row))
    assert names
    w = csv.DictWriter(out, names, lineterminator="\n")
    w.writeheader()
    w.writerows(seq)
    check(filename + ".csv", out.getvalue(), write)


def hashes(row, *keys):
    assert all(re.fullmatch("[0-9a-f]{64}", row[k]) for k in keys)


def plan():
    queue = records("tickets")
    inputs = {r["id"]: r for r in records("triage")}
    keys = sorted(inputs)
    rng = Random(7654163)
    rng.shuffle(keys)
    assert [j["id"] for j in queue] == keys and len(keys) == 114
    status = Counter(j["status"] for j in queue)
    assert status == {"linked": 109, "abstention": 5}
    assert sum(x["clipped"] for x in queue) == 11
    assert sum(bool(x["masked_earlier"]) for x in queue) == 75
    assert sum(x["masked_earlier"] for x in queue) == 963
    assert sum(x["masked_discussion"] for x in queue) == 1
    masters = {r["id"]: r for r in records("after-frame")}
    writers = {r["id"]: r for r in rows("triage-writers")}
    labels = {r["id"]: r for r in rows("thread-judgments")}
    probes = records("ticket-hooks")
    assert [p["id"] for p in probes] == keys
    prompt = digest(constant("ticket_prepare.py", "BRIEF"))
    sep = len(constant("ticket_prepare.py", "SEPARATOR").encode())
    _, _, programs = calibration()
    for i, (job, mock) in enumerate(zip(queue, probes), 1):
        k = job["id"]
        arms = list(ARMS)
        rng.shuffle(arms)
        assert arms == job["arms"]
        text, writer, row, old = inputs[k], writers[k], labels[k], masters[k]
        assert job["prompt"] == prompt
        assert job["project"] == row["project"] == text["project"] == old["repo"]
        assert job["opened"] == old["created"] == text["opened"] > text["last"]
        assert job["base"] == old["base"] and job["landing"] == old["landing"]
        hashes(job, "issue", "expanded", "discussion", "earlier", "note", "prompt")
        hashes(job, "raw_earlier", "raw_discussion")
        assert job["raw_discussion"] == writer["origin"] == text["digest"]
        for field in ("earlier", "discussion"):
            assert (job[field] != job["raw_" + field]) == bool(job["masked_" + field])
        assert job["note"] == writer["memo"]
        linked = job["status"] == "linked"
        assert linked == bool(job["chars"]) == (writer["abstain"] == "0")
        assert mock["status"] == job["status"]
        assert mock["archive"] == mock["head"] == job["head"] != mock["source"]
        assert mock["source_bytes"] == mock["discussion_bytes"] + mock["archive_bytes"] + sep
        assert mock["discussion_bytes"] >= text["chars"]
        if linked:
            assert mock["summary"] == mock["archive"]
            assert mock["summary_bytes"] == mock["archive_bytes"]
            assert bool(mock["chars"]) == mock["returned"]
            assert not mock["full"] or mock["returned"]
        else:
            assert "summary" not in mock and "full" not in mock
        urls = text["urls"]
        target = urls.index(row["target_ref"]) + 1 if row["target_ref"] else None
        proposal = urls.index(row["proposal"]) + 1 if row["proposal"] else None
        n = int(row["number"])
        program = digest(programs[n]) if n in programs else ""
        assert bool(program) == (row["class_"] == "choice" and row["check"] == "required")
        yield dict(
            sequence=i,
            id=k,
            project=job["project"],
            number=n,
            arms=arms,
            real=[x for x in arms if linked or x != "summary"],
            mock=mock,
            job=job,
            writer=writer,
            label=row,
            program=program,
            target=target,
            proposal=proposal,
            comments=len(urls),
        )


def labels(r, raw):
    assert raw["target"] == r["target"] and raw["proposal"] == r["proposal"]

    def flags(event):
        words = set()
        if event.get("failed"):
            return words
        c = event.get("whole", [])
        partial = event.get("part", [])
        marks = c + partial + event.get("header", [])
        assert len(marks) == len(set(marks))
        assert all(1 <= i <= r["comments"] for i in marks)
        if event.get("file"):
            words.add("file")
            words.add("separate" if event["file"] == "discussion.txt" else "issue")
        if event.get("issue"):
            words.add("whole_issue")
        if event.get("thread"):
            assert len(c) == r["comments"]
            words.add("thread")
        if c or partial:
            words.add("discussion")
        if partial:
            words.add("partial")
        if r["target"] in c:
            words.add("target")
        if r["target"] in partial:
            words.add("part_target")
        if r["proposal"] in c:
            words.add("proposal")
        if event.get("automatic") == "whole":
            words.update(("auto", "handoff"))
            if event["tool"] == "SessionStart":
                words.add("start")
            else:
                words.add("search_hook" if event.get("search") else "read_hook")
        if event.get("explicit") == "whole":
            words.update(("manual", "handoff"))
        if "part" in (event.get("explicit"), event.get("automatic")):
            words.add("part_note")
        words.update(k for k in ("search", "history") if event.get(k))
        return words

    all_events = raw["returns"]
    assert all(x["step"] == i for i, x in enumerate(all_events))
    seen, early = set(), set()
    for e in all_events:
        assert (e["before"] is not None) == raw["timing"]
        x = flags(e)
        seen.update(x)
        if e["before"]:
            early.update(x)
        if "range_sha" in e:
            hashes(e, "range_sha")
    assert early <= seen <= set(TEXT)
    verified = sum(bool(e.get("verified")) for e in all_events)
    assert verified <= raw["meter"]
    flow = dict(
        calls=raw["calls"],
        denied=raw["denied"],
        no_return=raw["no_return"],
        failed=sum(bool(e.get("failed")) for e in all_events),
        attempts=raw["edit_attempts"],
        edited=int(raw["edited"]),
        timing=int(raw["timing"]),
        meter=raw["meter"],
        verified=verified,
        unmatched=raw["unmatched"],
        clipped=sum(bool(e.get("clipped")) for e in all_events),
        hook_error=sum(bool(e.get("hook_error")) for e in all_events),
    )
    for name in ("lookup", "show", "status"):
        flow["ask_" + name] = raw["explicit_attempts"].get(name, 0)
    for name in TEXT:
        flow["saw_" + name] = int(name in seen)
        flow["pre_" + name] = int(name in early) if raw["timing"] else None
    return flow


def outcome(r, result):
    status = result["submission"]
    flags = {k: int(result[k]) for k in LEVELS}
    assert all(v in (0, 1) for v in flags.values())
    patch = result["patch"]
    if status != "patch":
        assert status in {"empty", "invalid"} and not patch and not any(flags.values())
    else:
        hashes(result, "test1", "test2", "patch")
        assert bool(flags["resolved"]) == (result["status"] == "reproduced")
        second = result["repeat"] == "reproduced"
        assert int(result["second"]) == int(second)
        assert flags["double"] == flags["resolved"] * second
        assert flags["disagree"] == abs(flags["resolved"] - int(second))
        if flags["resolved"]:
            assert all(int(result[k]) == 0 for k in ("missing", "lost"))
            assert int(result["flipped"]) == int(result["required"]) > 0
            assert int(result["stayed"]) == int(result["regressions"]) > 0
    if r["program"]:
        a, b = result["focused1"], result["focused2"]
        if patch:
            assert result["program"] == r["program"] and a and b
        else:
            assert not a and not b
        flags.update(
            choice=int(a == b == "pass"),
            choice_unclear=int(
                a != b or a in {"timeout", "unavailable", "ImportError", "other", "RuntimeError"}
            ),
            selector=int(result["target1"] == result["target2"] == "passed"),
        )
    return dict(**flags, status=result["status"], file_count=int(result["file_count"]), patch=patch)


def observe(frame, returns, repaired):
    physical = [(j["id"], a) for j in frame for a in j["real"]]
    seen = [(r["id"], r["arm"]) for r in returns]
    assert seen == physical[: len(seen)]
    assert seen == [(r["id"], r["arm"]) for r in repaired]
    assert len({r["session"] for r in returns}) == len(seen)
    raw = dict(zip(seen, zip(returns, repaired)))
    compare, rows_out = {}, []
    for r in frame:
        k = r["id"]
        for seq, arm in enumerate(r["arms"]):
            actual = arm if arm in r["real"] else r.get("fallback", {}).get(arm, "archive")
            if (k, actual) not in raw:
                continue
            ret, result = raw[k, actual]
            assert r["mock"][actual] == ret["head"]
            hashes(ret, "session", "submission", "ranges", "request")
            assert ret["session"] == result["session"] and ret["submission"] == result["source_sha"]
            assert ret["model"] == "claude-opus-5-5"
            flow = labels(r, ret)
            empirical = outcome(r, result)
            if result["patch"]:
                assert ret["edited"]
                pair = result["test1"], result["test2"]
                assert compare.setdefault((k, result["patch"]), pair) == pair
            values = {
                t: ret[t]
                for t in ("model", "client", "seconds", "input", "read", "write", "output")
            }
            rows_out.append(
                dict(
                    id=k,
                    project=r["project"],
                    number=r["number"],
                    arm=arm,
                    slot=seq,
                    reuse=actual if actual != arm else "",
                    session_hash=ret["session"],
                    **values,
                    **flow,
                    **empirical,
                )
            )
    return rows_out, len(compare)
