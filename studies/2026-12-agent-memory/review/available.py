"""Audit the support for each later executable choice independently of receipt of any note."""

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict

try:
    from .verify import PAPER, records, rows
except ImportError:
    from verify import PAPER, records, rows

NAMES = ("request", "discussion", "handoff")
ORDINARY = ("request", "discussion", "comment")
ARMS = ("archive", "summary", "source")


def ratings(name):
    with (PAPER / (name + ".tsv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def ratings_by_id():
    previous = {int(r["number"]): r for r in rows("thread-judgments")}
    jobs = {r["id"]: r for r in records("triage")}
    eligible = {
        n for n, r in previous.items() if r["class_"] == "choice" and r["check"] == "required"
    }
    selected = ratings("available")
    assert len(eligible) == 24 and [int(r["number"]) for r in selected] == sorted(eligible)
    out = {}
    for r in selected:
        n = int(r["number"])
        old = previous[n]
        k = old["id"]
        j = jobs[k]
        c = int(r["comment"])
        assert old["skipped"] == "0" and len(r["reason"]) > 40
        assert all(r[x] in ("D", "P", "N", "I") for x in NAMES)
        assert 0 <= c <= len(j["urls"]) and (c == 0 or r["discussion"] == "D")
        assert r["competing"] == "-" or set(r["competing"]) <= set("rdhc")
        assert c or "c" not in r["competing"]
        out[k] = dict(**r, url=j["urls"][c - 1] if c else "", earlier=old["note"])
    assert len(out) == len(selected)
    return out


def digest(session):
    return hashlib.sha256(("ordinary-evidence|" + session).encode()).hexdigest()


def seen(raw, a, with_note=("summary",)):
    """Use whole observed returns only, then require the separate content judgment."""
    ea = [e for e in raw["returns"] if e["before"] and not e.get("failed")]
    assert all((e["before"] is not None) == raw["timing"] for e in raw["returns"])
    complete = dict(
        request=any(e.get("issue") for e in ea),
        discussion=any(e.get("thread") for e in ea),
        comment=any(int(a["comment"]) in e.get("whole", []) for e in ea),
        handoff=any("whole" in (e.get("automatic"), e.get("explicit")) for e in ea),
    )
    direct = {k: int(s and (k == "comment" or a[k] == "D")) for k, s in complete.items()}
    ordinary = any(direct[t] for t in ORDINARY)
    conflicting = "".join(k[0] for k, v in complete.items() if v and k[0] in a["competing"])
    assert raw["arm"] in with_note or not direct["handoff"]
    return dict(
        number=int(a["number"]),
        id=raw["id"],
        arm=raw["arm"],
        session=raw["session"],
        timing=int(raw["timing"]),
        attempted=int(raw["edit_attempts"] > 0),
        supporting_url=a["url"],
        competing=conflicting,
        **direct,
        ordinary=int(ordinary),
        combined=int(ordinary or direct["handoff"]),
        only=int(not ordinary and direct["handoff"]),
    )


def gaps(physical, cases, with_note=("summary",)):
    """No grades used. The expanded-ticket arm has no manual re-rating."""
    todo = []
    for raw in physical:
        k = raw["id"]
        if k in cases and raw["arm"] != "source" and raw["timing"]:
            result = seen(raw, cases[k], with_note)
            if not result["ordinary"]:
                todo.append(raw)
    return sorted(todo, key=lambda r: digest(r["session"]))


def audit(cases, physical, stem="ordinary", with_note=("summary",)):
    todo = gaps(physical, cases, with_note)
    flags = records(stem + "-inventory")
    marks = ratings(stem + "-judgments")
    assert len(flags) == len(todo) == len(marks)
    out = {}
    for i, (raw, inv, r) in enumerate(zip(todo, flags, marks), 1):
        key = raw["session"]
        assert inv["card"] == i == int(r["card"])
        assert inv["number"] == int(cases[raw["id"]]["number"]) == int(r["number"])
        assert inv["key"] == digest(key)
        steps = set()
        for info in inv["events"]:
            step = info["step"]
            event = raw["returns"][step]
            assert event["before"] and not event.get("failed")
            assert event["tool"] == info["tool"] and event["step"] == step
            assert event["ordinary_sha"] == info["hash"]
            assert event["ordinary_chars"] == info["chars"]
            assert step not in steps and info["chars"] >= 0 and len(info["hash"]) == 64
            if info["clipped"]:
                assert event["clipped"]
            steps.add(step)
        assert steps == {x["step"] for x in raw["returns"] if x["before"] and "ordinary_sha" in x}
        assert r["support"] in ("D", "P", "N", "I")
        if r["step"]:
            assert int(r["step"]) in steps
        else:
            assert r["support"] == "N"
        assert len(r["reason"]) > 20
        out[key] = dict(
            card=i,
            judgment=r["support"],
            clipped=int(any(e["clipped"] for e in inv["events"])),
            extra=int(r["support"] == "D"),
        )
    return out


def paths(physical, cases, judged, stem="tickets", with_note=("summary",)):
    observed = {(r["id"], r["arm"]): r for r in rows(stem + "-sessions")}
    for raw in physical:
        k = raw["id"]
        if k not in cases:
            continue
        row = seen(raw, cases[k], with_note)
        a = row["arm"]
        s = observed[k, a]
        assert s["session_hash"] == raw["session"] and not s["reuse"]
        extra = judged.get(raw["session"], dict(card="", judgment="", clipped="", extra=0))
        assert bool(extra["card"]) == (a != "source" and row["timing"] and not row["ordinary"])
        detail = {n: int(s[n]) for n in ("choice", "selector", "resolved", "choice_unclear")}
        for name in (
            "whole_issue",
            "thread",
            "target",
            "handoff",
            "search_hook",
            "read_hook",
            "manual",
        ):
            detail["pre_" + name] = s["pre_" + name]
        if row["timing"]:
            assert row["request"] <= int(detail["pre_whole_issue"])
            assert row["discussion"] <= int(detail["pre_thread"])
            assert row["handoff"] <= int(detail["pre_handoff"])
        yield dict(
            **row,
            **extra,
            **detail,
            revised=row["combined"] or extra["extra"],
            revised_ordinary=row["ordinary"] or extra["extra"],
            revised_only=row["only"] * (1 - extra["extra"]),
        )


def count(sample):
    c = Counter(n=len(sample))
    for r in sample:
        for name in (
            "attempted",
            "request",
            "discussion",
            "comment",
            "handoff",
            "ordinary",
            "combined",
            "only",
            "extra",
            "revised",
            "revised_only",
            "revised_ordinary",
            "choice",
            "choice_unclear",
            "selector",
            "resolved",
        ):
            c[name] += int(r[name])
        c["competing"] += int(bool(r["competing"]))
        c["choice_only"] += int(bool(r["choice"] and not r["resolved"]))
    return c


def contrasts(paired, prefix):
    ordinary = prefix + "ordinary"
    combined = "revised" if prefix else "combined"
    only = prefix + "only"
    current = [a for a, b in paired]
    reference = [b for a, b in paired]
    exclusive = [(a, b) for a, b in paired if a[only]]
    delta = sum(a[combined] - b[combined] for a, b in paired)
    via_source = sum(a[ordinary] - b[ordinary] for a, b in paired)
    assert delta == via_source + len(exclusive)
    c = dict(
        assigned=len(paired),
        search=count(reference),
        linked=count(current),
        added=delta,
        ordinary_change=via_source,
        exclusive=count([a for a, b in exclusive]),
    )
    for label, group in (
        ("new", [(a, b) for a, b in exclusive if not b[ordinary]]),
        ("replacement", [(a, b) for a, b in exclusive if b[ordinary]]),
        ("lost", [(a, b) for a, b in paired if b[combined] and not a[combined]]),
        ("only", exclusive),
    ):
        c[label] = count([a for a, b in group])
        for field in ("choice", "selector", "resolved"):
            c[label][field + "_gain"] = sum(a[field] > b[field] for a, b in group)
            c[label][field + "_loss"] = sum(a[field] < b[field] for a, b in group)
    return c


def summarize(data):
    by = defaultdict(dict)
    for r in data:
        assert r["arm"] not in by[r["id"]]
        by[r["id"]][r["arm"]] = r
    ready = [r for r in data if r["timing"]]
    groups = {}
    for a in ARMS:
        sample = [r for r in ready if r["arm"] == a]
        by_path = {}
        for i, j in ((0, 0), (0, 1), (1, 0), (1, 1)):
            by_path[f"{i}/{j}"] = count(
                [r for r in sample if r["ordinary"] == i and r["handoff"] == j]
            )
        groups[a] = dict(
            timing=count(sample), all=count([r for r in data if r["arm"] == a]), paths=by_path
        )
    eligible = [
        (t["summary"], t["archive"])
        for t in by.values()
        if all(a in t and t[a]["timing"] for a in ("summary", "archive"))
    ]
    attempted = [(a, b) for a, b in eligible if a["attempted"] and b["attempted"]]
    for prefix in ("", "revised_"):
        for label, pairs in (("matched", eligible), ("edited", attempted)):
            groups[prefix + label] = contrasts(pairs, prefix)
    return groups


def show(assigned):
    return {s: dict(sorted(Counter(r[s] for r in assigned.values()).items())) for s in NAMES}


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser()
    p.add_argument("--inputs", action="store_true")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    lookup = ratings_by_id()
    print("24 directly checked decisions", show(lookup))
    if not args.inputs:
        physical = records("ticket-returns")
        judgments = audit(lookup, physical)
        evidence = list(paths(physical, lookup, judgments))
        report = summarize(evidence)
        emit_table("available-evidence", evidence, args.write)
        check(
            "available-results.json",
            json.dumps(report, sort_keys=True, indent=2) + "\n",
            args.write,
        )
        print(report["matched"])
