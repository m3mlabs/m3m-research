"""Recheck discovery, response groups and the time that source evidence was available."""

import argparse
import json
from collections import Counter, defaultdict

from available import ratings_by_id, seen
from threads import check
from ticket_paths import emit_table
from ticket_requests import INPUT, TOOLS, describe
from verify import records, rows

EDIT = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
ARMS = ("summary", "linked", "preserved")


def timeline(raw, w):
    for k in ("id", "arm", "session"):
        assert w[k] == raw[k]
    groups, calls = w["groups"], w["calls"]
    assert groups and len(calls) == raw["calls"]
    assert all(len(g) == 3 and min(g) >= 0 for g in groups)
    assert all(a != b for a, b in zip(groups, groups[1:]))
    for field in ("request", "group"):
        assert all(a[field] <= b[field] for a, b in zip(calls, calls[1:]))
    g = [sum(v) for v in zip(*groups)]
    exact = g == [raw[k] for k in INPUT]
    tools, mapped = defaultdict(set), {}
    ev = raw["returns"]
    assert ev[0]["tool"] == "SessionStart" and ev[0]["step"] == 0
    for c in calls:
        verb = c["action"]
        assert verb in EDIT | set(TOOLS) and 1 <= c["group"] <= len(groups)
        tools[c["group"]].add(verb)
        assert "result" not in c or c["request"] < c["result"]
        if c.get("denied"):
            assert c.get("error") and "step" not in c
        if c.get("named"):
            assert verb == "Read"
        if "step" not in c:
            continue
        i = c["step"]
        assert i > 0 and i not in mapped and ev[i]["step"] == i
        mapped[i] = c
        assert ev[i]["tool"] == (
            "Bash"
            if verb in {"git", "other_m3m", "worklog", "shell", "lookup", "show", "status"}
            else verb
        )
        if ev[i].get("file") == "discussion.txt" and "hits" in w:
            assert c.get("named")
    assert len(mapped) == len(ev) - 1 == len(calls) - raw["no_return"]
    assert raw["denied"] == sum(bool(c.get("denied")) for c in calls)
    edit = [c for c in calls if c["action"] in EDIT]
    assert len(edit) == raw["edit_attempts"]
    if edit:
        first = min(c["request"] for c in edit)
        assert all(ev[i]["before"] == (c["hook"] < first) for i, c in mapped.items())
    for name in ("lookup", "status", "show"):
        assert raw["explicit_attempts"].get(name, 0) == sum(c["action"] == name for c in calls)
    return mapped, tools, edit, exact


def access(events, category):
    return [e for e in events if not e.get("failed") and category(e)]


def recalc(raw, w, case):
    mapped, by_group, edit, exact = timeline(raw, w)
    calls = w["calls"]
    out = dict(
        id=w["id"],
        arm=w["arm"],
        session=w["session"],
        exact=int(exact),
        n_group=len(w["groups"]),
        calls=len(calls),
        attempts=len(edit),
        no_time=int(not raw["timing"]),
        missing=sum("result" not in c for c in calls),
    )
    named = [c for c in calls if c.get("named")]
    count = Counter(c["action"] for c in calls)
    for name in ("Grep", "Glob", "Read", "lookup", "status", "show", "git", "worklog"):
        out[name] = count[name]
        out["denied_" + name] = sum(c["action"] == name and c.get("denied", False) for c in calls)
        out["ok_" + name] = sum(
            c["action"] == name
            and "step" in c
            and "result" in c
            and not c.get("error")
            and not raw["returns"][c["step"]].get("failed")
            for c in calls
        )
    for key, chosen in (
        ("all", range(1, len(w["groups"]) + 1)),
        ("with", [i for i in by_group if "lookup" in by_group[i]]),
        ("alone", [i for i in by_group if by_group[i] == {"lookup"}]),
    ):
        out[key + "_groups"] = len(chosen)
        for j, label in enumerate(INPUT):
            out[key + "_" + label] = sum(w["groups"][i - 1][j] for i in chosen)

    def earlier(e, boundary, strict):
        if not e["step"]:
            return True
        c = mapped[e["step"]]
        if any(c["hook"] >= b["request"] for b in boundary):
            return False
        if not strict:
            return True
        return (
            exact
            and "result" in c
            and not c.get("error")
            and all(c["result"] < b["request"] and c["group"] < b["group"] for b in boundary)
        )

    ev = raw["returns"]
    out["start_note"] = int(ev[0].get("automatic") == "whole")
    out["calibrated"] = int(bool(case))
    for label, strict in (("clock", False), ("prior", True)):
        changed = [
            dict(e, before=earlier(e, edit, strict) if e["before"] is not None else None)
            for e in ev
        ]
        if not strict:
            assert changed == ev
        assert all(not e["before"] or ev[e["step"]]["before"] for e in changed)
        seq = [e for e in changed if e["before"]]
        out[label + "_thread"] = int(bool(access(seq, lambda e: e.get("thread"))))
        out[label + "_note"] = int(bool(access(seq, full)))
        if case:
            score = seen(dict(raw, returns=changed), case, ARMS)
            for k in ("ordinary", "handoff", "combined", "only"):
                out[label + "_" + k] = score[k]
        else:
            for k in ("ordinary", "handoff", "combined", "only"):
                out[label + "_" + k] = 0
    for key in ("thread", "note", "ordinary", "handoff", "combined"):
        assert out["prior_" + key] <= out["clock_" + key]
    if "hits" not in w:
        return out
    for i, k in w["hits"]:
        e = ev[i]
        assert not e.get("failed")
        if k == "ordinary":
            assert "ordinary_sha" in e
        elif k == "manual":
            assert e["tool"] == "Bash" and "ordinary_sha" not in e
        else:
            assert k == "hook"
    out["reads"] = len(named)
    out["read_denied"] = sum(bool(c.get("denied")) for c in named)
    out["read_error"] = sum(bool(c.get("error")) for c in named)
    out["read_ok"] = len(access(ev, lambda e: e.get("file") == "discussion.txt"))
    out["other_thread"] = int(
        bool(access(ev, lambda e: e.get("thread") and e.get("file") != "discussion.txt"))
    )
    for label, strict in (("before", False), ("earlier", True)):
        seq = access(ev, lambda e: bool(named) and earlier(e, named, strict))
        indices = {e["step"] for e in seq}
        out[label + "_clipped"] = int(any(e.get("clipped") for e in seq))
        out[label + "_note"] = int(bool(access(seq, full)))
        out[label + "_thread"] = int(bool(access(seq, lambda e: e.get("thread"))))
        clues = [(ev[i]["tool"], k) for i, k in w["hits"] if i in indices]
        for k in ("ordinary", "manual", "hook"):
            out[label + "_" + k] = int(any(category == k for _, category in clues))
        out[label + "_any"] = int(bool(clues))
        for tool in ("Grep", "Read", "Glob", "Bash"):
            out[label + "_" + tool] = int((tool, "ordinary") in clues)
        out[label + "_neither"] = int(bool(named) and not out[label + "_note"] and not clues)
        out[label + "_both"] = int(out[label + "_note"] and bool(clues))
    return out


def full(e):
    return "whole" in (e.get("automatic"), e.get("explicit"))


def calculate(study):
    cases = ratings_by_id()
    source = "ticket" if study == "tickets" else "unmarked"
    stream = records(source + "-returns")
    actions = records(source + "-requests")
    subjects = {r["session_hash"]: r for r in rows(study + "-sessions") if not r["reuse"]}
    assert len(stream) == len(actions) == len(subjects)
    saved = []
    for r, a in zip(stream, actions):
        row = recalc(r, a, cases.get(r["id"]))
        s = subjects[r["session"]]
        assert s["id"] == r["id"] and s["arm"] == r["arm"]
        for source, field in [("clock_note", "pre_handoff"), ("clock_thread", "pre_thread")]:
            assert row[source] == int(s[field] or 0)
        saved.append(row)
    assert len(saved) == len({r["session"] for r in saved})
    eligible = {r["id"] for r in saved if r["arm"] in ARMS}
    summary = {}
    for arm in sorted({r["arm"] for r in saved}):
        current = [r for r in saved if r["arm"] == arm]
        for key, items in (
            (arm, current),
            (arm + "_matched", [r for r in current if r["id"] in eligible]),
        ):
            table = describe([{k: v for k, v in r.items() if k != "session"} for r in items])
            summary[key] = table
    return saved, summary


def check_clock():
    # A listing or note can be present at a hook while the associated client message
    # is still streaming commands. The clock and group definitions then differ.
    meta = dict(id="test", arm="linked", session="s")
    t = dict(
        **meta,
        calls=3,
        denied=1,
        no_return=1,
        edit_attempts=1,
        timing=True,
        input=4,
        read=9,
        write=6,
        explicit_attempts={},
        returns=[
            dict(step=0, tool="SessionStart", before=True),
            dict(step=1, tool="Glob", ordinary_sha="t", automatic="whole", before=True),
            dict(step=2, tool="Edit", before=False),
        ],
    )
    a = dict(
        **meta,
        hits=[[1, "ordinary"]],
        groups=[[2, 2, 4], [2, 7, 2]],
        calls=[
            dict(action="Glob", group=1, request=1, hook=2, result=3, step=1),
            dict(action="Read", group=1, request=4, result=5, denied=True, error=True, named=True),
            dict(action="Edit", group=2, request=6, hook=7, result=8, step=2),
        ],
    )
    example = recalc(t, a, None)
    assert example["before_both"] == example["prior_note"] == example["read_denied"] == 1
    assert example["read_ok"] == example["earlier_any"] == example["earlier_note"] == 0
    a["calls"][1]["group"] = 2
    assert recalc(t, a, None)["earlier_both"] == 1
    a["calls"][0]["result"] = 9
    shifted = recalc(t, a, None)
    assert shifted["clock_note"] == 1 and shifted["prior_note"] == shifted["earlier_both"] == 0


def main():
    check_clock()
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--earlier", action="store_true")
    args = p.parse_args()
    for study in ["tickets"] if args.earlier else ["tickets", "unmarked"]:
        result, summary = calculate(study)
        prefix = study + "-discovery"
        emit_table(prefix, result, args.write)
        check(prefix + ".json", json.dumps(summary, indent=2, sort_keys=True) + "\n", args.write)
        for a, s in summary.items():
            if a.endswith("_matched"):
                continue
            v = s["total"]
            print(study, a, s["n"], v["exact"], v["clock_combined"], v["prior_combined"])


if __name__ == "__main__":
    main()
