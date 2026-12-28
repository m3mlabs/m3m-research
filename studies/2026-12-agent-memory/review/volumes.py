"""Match the unit counts to the actual schedule and produce descriptive archive sizes."""

import argparse
import csv
import hashlib
import json
import statistics
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "paper"
R = ROOT / "results"


def get(name):
    return json.loads((P / (name + ".json")).read_text(encoding="utf-8"))


def indexed(path):
    with path.open(encoding="utf-8", newline="") as f:
        data = list(csv.DictReader(f) if path.suffix == ".csv" else map(json.loads, f))
    by_id = {r["id"]: r for r in data}
    assert len(data) == len(by_id)
    return by_id


def sizes(values):
    return dict(
        n=len(values),
        minimum=min(values),
        median=statistics.median(values),
        maximum=max(values),
        above128=sum(x > 131072 for x in values),
        million=sum(x > 1000000 for x in values),
    )


def releases():
    controls = {r["id"]: r for r in get("controls")}
    tasks = {r["id"]: r for r in get("schedule")["assignments"]}
    records = indexed(P / "archive-sizes.jsonl")
    assert records.keys() == tasks.keys() == controls.keys() and len(tasks) == 192
    for k, r in records.items():
        c, job = controls[k], tasks[k]
        assert c["digest"] == r["material"]
        assert c["items"] == r["archive"]["n"] and c["bytes"] == r["archive"]["size"]
        assert r["latest"]["n"] == len(c["ranks"]) == (4 if job["lapse"] else 6)
        assert r["customer"]["n"] == 2 * r["latest"]["n"]
        assert r["approvals"]["n"] == 360 + r["customer"]["n"]
        assert r["ranked"]["n"] == len(c["hits"]) == 3 and r["notes"]["n"] == 6
        for metric in ("tokens", "size"):
            assert [r[j][metric] for j in ("archive", "approvals", "customer", "latest")] == sorted(
                [r[j][metric] for j in ("archive", "approvals", "customer", "latest")], reverse=True
            )
        for part, value in r.items():
            if isinstance(value, dict):
                assert value["size"] >= value["tokens"] >= value["n"] > 0
    for e in get("example-task"):
        measured = records[e["id"]]
        reasons = [
            v["text"] for v in sorted(e["approvals"], key=lambda a: a["order"]) if v["version"] == 1
        ]
        h = hashlib.sha256(
            json.dumps(reasons, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        assert h == measured["notes_digest"]
        assert sum(len(x.encode()) for x in reasons) == measured["notes"]["size"]
        current = [v["body"] for v in e["approvals"] if v["version"] == 1 and v["available"]]
        assert sum(len(x.encode()) for x in current) == measured["latest"]["size"]

    def parts(group):
        return {
            key: sizes([r[key]["tokens"] for r in group])
            for key in ("archive", "approvals", "customer", "latest", "ranked", "notes")
        }

    return {
        name: parts([r for k, r in records.items() if tasks[k]["lapse"] == state])
        for name, state in [("full", False), ("expiry", True)]
    }


def public():
    frame = indexed(R / "replay.csv")
    changes = indexed(R / "replay-availability.csv")
    rows = indexed(P / "reader-sizes.jsonl")
    native = indexed(P / "field.jsonl")
    ticket = indexed(P / "tickets.jsonl")
    triage = indexed(P / "triage-writers.csv")
    assert rows.keys() == {k for k, r in frame.items() if r["twice"] == "1"} and len(rows) == 167
    assert native.keys() == {k for k, r in rows.items() if "field" in r} and len(native) == 59
    assert (
        ticket.keys() == triage.keys() == {k for k, r in rows.items() if "ticket" in r}
        and len(ticket) == 114
    )
    for k, t in rows.items():
        s = frame[k]
        assert t["cutoff"] < t["opened"] == datetime.fromisoformat(s["opened"]).timestamp()
        delta = t["earlier"] - int(s["worklog"])
        assert delta >= 0 and 0 <= t["updated"] <= int(s["worklog"])
        assert (delta + t["updated"] > 0) == (t["assignment"] != s["document_hash"])
        if delta + t["updated"] == 0:
            assert t["tokens"] == int(s["tokens"])
        if k in native:
            job = native[k]
            assert s["in_queue"] == "1" and job["worklog"] == t["earlier"]
            assert (k in changes) == (t["assignment"] != s["document_hash"])
            assert job["fingerprint"] == t["assignment"] and job["count"] == t["field"]["count"]
            assert (t["field"]["notes"] == 0) == (job["count"] == 0)
            if k in changes:
                assert changes[k]["documents"] == t["assignment"] and t["updated"] == int(
                    changes[k]["updated"]
                )
        if k in ticket:
            job = ticket[k]
            actual = t["ticket"]
            assert t["opened"] == job["opened"] and job["worklog"] == t["earlier"]
            assert actual["earlier"] == job["earlier"] and actual["notes"] == int(
                triage[k]["memo_tokens"]
            )
            assert job["masked_earlier"] or actual["tokens"] == t["tokens"]
            assert job["masked_discussion"] or actual["comments"] == int(triage[k]["source_tokens"])
    summary = {}
    counts = get("population")
    for name, subset in (
        ("opening", [r for r in frame.values() if r["document_hash"]]),
        ("eligible", [r for r in frame.values() if r["in_queue"] == r["reviewable"] == "1"]),
        ("public", [frame[k] for k in rows]),
        ("field", [frame[k] for k in native]),
        ("ticket", [frame[k] for k in ticket]),
    ):
        a = summary[name] = dict(screen=sizes([int(v["tokens"]) for v in subset]))
        if name != "ticket":
            m = counts[name]
            assert m["n"] == a["screen"]["n"] and m["median_tokens"] == a["screen"]["median"]
            assert m["archive_above128k"] == a["screen"]["above128"]
        if name in ("opening", "eligible"):
            continue
        members = [rows[r["id"]] for r in subset]
        a["assignment"] = sizes([r["tokens"] for r in members])
        a["additional"] = sum(r["earlier"] != int(frame[r["id"]]["worklog"]) for r in members)
        a["updated"] = sum(r["updated"] > 0 for r in members)
        if name in ("ticket", "field"):
            for attr in ("request", "comments", "notes"):
                a[attr] = sizes([t[name][attr] for t in members])
            if name == "ticket":
                a["masked"] = sizes([t[name]["tokens"] for t in members])
                a["outside_sympy"] = sizes(
                    [
                        t[name]["tokens"]
                        for t in members
                        if frame[t["id"]]["project"] != "sympy/sympy"
                    ]
                )
    return summary


def run(write):
    result = dict(releases=releases(), public=public())
    encoded = (json.dumps(result, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()
    path = P / "text-sizes.json"
    if write and not path.exists():
        path.write_bytes(encoded)
    assert path.read_bytes() == encoded
    print("Reconciled 192 release archives, 167 public timelines and 59 + 114 native inputs")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
