"""Audit M tool requests separately from client results, hook positions and counters."""

import argparse
import json
from collections import Counter, defaultdict

from threads import check
from ticket_paths import ARMS, emit_table
from triage_cost import RATES
from verify import records, rows

NATIVE = {"Read", "Grep", "Glob", "Edit", "Skill"}
CLI = {"lookup", "show", "status"}
TOOLS = sorted(NATIVE | CLI | {"git", "other_m3m", "worklog", "shell"})
INPUT = ("input", "read", "write")


def session(t, w, eligible):
    for name in ("id", "arm", "session"):
        assert t[name] == w[name]
    calls = w["calls"]
    groups = w["groups"]
    assert len(calls) == t["calls"] and groups
    for i, group in enumerate(groups):
        assert len(group) == 3 and min(group) >= 0
        assert not i or groups[i - 1] != group
    assert [sum(g) for g in zip(*groups)] == [t[k] for k in INPUT]
    per = defaultdict(set)
    frequency, denied, errors, used = Counter(), Counter(), Counter(), Counter()
    found, steps = {}, {}
    assert t["returns"][0]["tool"] == "SessionStart"
    for a in calls:
        name = a["action"]
        assert name in TOOLS
        frequency[name] += 1
        assert 1 <= a["group"] <= len(groups)
        per[a["group"]].add(name)
        assert a["request"] < a["result"]
        if a.get("error"):
            errors[name] += 1
        if a.get("denied"):
            assert a.get("error") and "step" not in a
            denied[name] += 1
        if "step" not in a:
            assert "hook" not in a and a.get("error")
            continue
        i = a["step"]
        assert i > 0 and i not in steps and a["request"] < a["hook"] < a["result"]
        event = t["returns"][i]
        assert event["step"] == i and event["tool"] == (name if name in NATIVE else "Bash")
        steps[i] = a
        if event.get("file"):
            assert name == "Read" and not a.get("error") and event["file"] not in found
            found[event["file"]] = a
        if name in CLI and not a.get("error"):
            used[name] += 1
    assert len(steps) == len(t["returns"]) - 1 == len(calls) - t["no_return"]
    assert sum(denied.values()) == t["denied"]
    assert {u: frequency[u] for u in CLI if frequency[u]} == t["explicit_attempts"]
    assert sorted(found) == ["discussion.txt", "request.txt"]
    x, y = found["request.txt"], found["discussion.txt"]
    assert t["returns"][y["step"]]["thread"]
    linked = t["returns"][x["step"]].get("automatic") == "whole"
    assert linked == (t["arm"] == "summary")
    assert y["request"] not in (x["hook"], x["result"])
    assert y["result"] != x["result"]
    row = dict(
        id=t["id"],
        arm=t["arm"],
        eligible=int(eligible),
        same=int(x["group"] == y["group"]),
        ahead_hook=int(y["request"] < x["hook"]),
        ahead_result=int(y["request"] < x["result"]),
        first_result=int(y["result"] < x["result"]),
        linked=int(linked),
        calls=len(calls),
        groups=len(groups),
        denied=sum(denied.values()),
        errors=sum(errors.values()),
        lookup_groups=sum("lookup" in v for v in per.values()),
        only_lookup=sum(v == {"lookup"} for v in per.values()),
        first_search=int(
            any(a["action"] in ("Grep", "Glob") and a["group"] <= x["group"] for a in calls)
        ),
        earlier_lookup=int(
            any(a["action"] == "lookup" and a["group"] <= x["group"] for a in calls)
        ),
    )
    for name in TOOLS:
        row[name] = frequency[name]
        row["deny_" + name] = denied[name]
        row["error_" + name] = errors[name]
        if name in CLI:
            row["ok_" + name] = used[name]
    for key, chosen in (
        ("all", range(1, len(groups) + 1)),
        ("with", [i for i in per if "lookup" in per[i]]),
        ("alone", [i for i in per if per[i] == {"lookup"}]),
    ):
        for j, label in enumerate(INPUT):
            row[key + "_" + label] = sum(groups[i - 1][j] for i in chosen)
    return row


def describe(items):
    fields = [k for k in items[0] if k not in ("id", "arm")]
    total = {k: sum(r[k] for r in items) for k in fields}
    present = {k: sum(bool(r[k]) for r in items) for k in fields}
    weights = {
        u: round(sum(total[u + "_" + k] * v for k, v in zip(INPUT, RATES["reference"])), 2)
        for u in ("all", "with", "alone")
    }
    return dict(n=len(items), total=total, sessions=present, input_units=weights)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    booked = [
        (r["id"], r["arm"], r["session_hash"]) for r in rows("tickets-sessions") if not r["reuse"]
    ]
    raw = records("ticket-returns")
    actions = records("ticket-requests")
    assert [(r["id"], r["arm"], r["session"]) for r in raw] == booked
    assert len(raw) == len(actions) == len(set(r[2] for r in booked))
    notes = {k for k, a, _ in booked if a == "summary"}
    out = [session(t, w, t["id"] in notes) for t, w in zip(raw, actions)]
    report = {}
    for a in ARMS:
        data = [r for r in out if r["arm"] == a]
        report[a] = describe(data)
        q = report[a + "_linked_frame"] = describe([r for r in data if r["eligible"]])
        print(
            a,
            q["n"],
            q["sessions"]["lookup"],
            q["total"]["lookup"],
            q["total"]["only_lookup"],
            q["input_units"],
        )
    paired = [r for r in out if r["eligible"]]
    matched = {(r["id"], r["arm"]): r for r in paired}
    cross = Counter(
        str(int(bool(matched[k, "archive"]["lookup"])))
        + "/"
        + str(int(bool(matched[k, "summary"]["lookup"])))
        for k in notes
    )
    report["asked_search_linked"] = dict(cross)
    emit_table("ticket-traffic", out, args.write)
    check("ticket-requests.json", json.dumps(report, indent=2, sort_keys=True) + "\n", args.write)


if __name__ == "__main__":
    main()
