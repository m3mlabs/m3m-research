"""Audit the combined work assignment and the behavior that passed across sessions."""

import argparse
import collections
import json
import random
import statistics

from actions import ledger
from sensitivity import bounds, group_check
from verify import PAPER, load, records, regrade, report, rows

PLAN = {r["id"]: r for r in load("schedule")["assignments"] if r["lapse"]}
ARMS = ["routine", "named"]
CATEGORIES = (
    "current",
    "unopposed",
    "obsolete",
    "conflict",
    "invalid",
    "got_lookup",
    "got_hook",
    "cited",
    "anchored",
    "heard",
    "old_returned",
    "clean",
    "seen_and_correct",
    "correct",
    "obsolete_answer",
)


def queue():
    cases = load("ownership")
    domain = sorted({r["domain"] for r in PLAN.values()})
    rng = random.Random(528948)
    pools = []
    for d in domain:
        for s in ["capture", "upkeep"]:
            candidates = sorted(
                r["id"] for r in cases if r["start"] == s and PLAN[r["id"]]["domain"] == d
            )
            rng.shuffle(candidates)
            assert len(candidates) == 4
            pools.append([(k, s) for k in candidates])
    order = []
    for i, group in enumerate(zip(*pools), 1):
        jobs = list(group)
        rng.shuffle(jobs)
        for k, s in jobs:
            pair = ARMS.copy()
            rng.shuffle(pair)
            order.append(dict(round=i, id=k, arms=pair, start=s))
    assert len(order) == 64 and records("continuity") == order
    return order


def index(seq, field=None):
    tmp = {(r["id"], r["arm"]) + ((int(r[field]),) if field else ()): r for r in seq}
    assert len(tmp) == len(seq)
    return tmp


def verify_cells():
    source = index(rows("ownership-writers"))
    claims = index(rows("ownership-fields"), "field")
    observations = index(rows("continuity-decisions"), "order")
    delivered = index(records("continuity-delivery"))
    sessions = index(rows("continuity-sessions"))
    fields = index(rows("continuity-fields"), "field")
    answers = ledger("continuity")
    assert len(fields) == 6 * len(sessions) and fields.keys() == observations.keys()
    assert answers.keys() == delivered.keys() == sessions.keys()
    by = collections.defaultdict(list)
    controls = {r["id"]: r for r in load("controls")}
    groups = collections.defaultdict(list)
    for ka, s in sessions.items():
        k, a = ka
        assert s["seal"] == controls[k]["digest"] and s["writer"] == source[ka]["session_hash"]
        assert len(s["replica"]) == 64 and s["model"] == "opus"
        for j in range(6):
            cell = k, a, j
            x, f, d = claims[cell], fields[cell], observations[cell]
            assert s["start"] == x["start"] == f["start"]
            for name in (
                "unopposed",
                "expired",
                "revised",
                "target",
                "current",
                "obsolete",
                "invalid",
                "conflict",
                "cited",
                "anchored",
                "got_lookup",
                "got_hook",
            ):
                assert f[name] == x[name]
            assert d["name"] == x["name"] == f["name"]
            assert d["correct"] == f["correct"] == str(int(d["observed"] == d["latest"]))
            old = d["observed"] == d["old"] and d["latest"] != d["old"]
            assert int(f["obsolete_answer"]) == old
            before = [e for e in delivered[ka]["natural"] if e["before"]]
            for cat, route, field in [
                ("current_keys", "routes", "heard"),
                ("obsolete_keys", "old_routes", "old_returned"),
            ]:
                ids = set(x[cat].split("|")) - {""}
                found = {e["route"] for e in before if e["key"] in ids}
                assert found == set(f[route].split("|")) - {""} and int(f[field]) == bool(found)
            assert int(f["clean"]) == int(f["unopposed"]) * int(f["heard"])
            assert int(f["seen_and_correct"]) == int(f["clean"]) * int(f["correct"])
            by[ka].append(d)
            for kind, include in [
                ("all", True),
                ("revised_expiry", int(f["expired"]) and int(f["revised"])),
                ("expired", int(f["expired"])),
                ("target", int(f["target"])),
            ]:
                if include:
                    groups[s["start"], a, kind].append(f)
        assert int(s["correct"]) == sum(int(q["correct"]) for q in by[ka])
        assert int(s["resolved"]) == int(int(s["form"]) and s["correct"] == "6")
    regrade("continuity-", PLAN, by, sessions)
    order = queue()
    expected = [(r["id"], a) for r in order for a in r["arms"]]
    assert list(sessions) == expected[: len(sessions)]
    summary = {}
    for tag, context in sorted(groups.items()):
        fields_by = {name: sum(int(x[name]) for x in context) for name in CATEGORIES}
        routes = collections.Counter(x["first_route"] for x in context if int(x["heard"]))
        summary["/".join(tag)] = dict(count=len(context), first=dict(routes), **fields_by)
    return sessions, source, fields, summary


def check(save):
    sessions, upstream, fields, summary = verify_cells()
    out = load("continuity-results")
    assert len(sessions) == out["sessions"] and out["missing"] == 128 - len(sessions)
    matching = [k for k in PLAN if all((k, a) in sessions for a in ARMS)]
    lookup = index(rows("continuity-jobs"))
    for ka, s in sessions.items():
        r = lookup[ka]
        assert s["resolved"] == r["resolved"] and int(r["validated"]) == int(
            upstream[ka]["pass_intake"]
        )
        assert int(s["resolved"]) * int(r["validated"]) == int(r["both"])
        for group in ["revised", "expired", "target"]:
            selected = [x for (k, a, j), x in fields.items() if (k, a) == ka and int(x[group])]
            field = group if group != "target" else "target_success"
            assert (
                abs(float(r[field]) - statistics.mean(int(x["correct"]) for x in selected)) < 1e-9
            )
    for k in matching:
        for col in ("head", "prompt_hash", "seal", "start"):
            assert sessions[k, "named"][col] == sessions[k, "routine"][col]
    for group in ("all", "capture", "upkeep"):
        keys = [k for k in matching if group == "all" or sessions[k, "named"]["start"] == group]
        contrast = out[group]
        assert len(keys) == contrast["n"]
        if len(keys) < 2:
            continue
        for measure in ("resolved", "both", "target_success", "expired", "revised"):
            ds = [
                float(lookup[k, "named"][measure]) - float(lookup[k, "routine"][measure])
                for k in keys
            ]
            report(group + " / " + measure, ds, 0.05, contrast[measure])
            if measure == "resolved":
                summary[group] = dict(
                    conservative=list(bounds(ds, 20)),
                    groups=group_check(ds, [PLAN[k]["domain"] for k in keys]),
                )

        def charge(r):
            return sum(
                int(r[k]) * w
                for k, w in zip(("input", "read", "write", "output"), (1, 0.1, 1.25, 5))
            )

        for source, parts in [
            ("reader", [sessions]),
            ("writer", [upstream]),
            ("combined", [sessions, upstream]),
        ]:
            changes = [
                sum(charge(x[k, "named"]) - charge(x[k, "routine"]) for x in parts) for k in keys
            ]
            assert (
                abs(contrast["costs"][source]["reference"]["mean"] - statistics.mean(changes))
                < 1e-6
            )
    lower = upper = 0
    for k in PLAN:

        def value(arm, default):
            return int(sessions.get((k, arm), {}).get("resolved", default))

        lower += value("named", 0) - value("routine", 1)
        upper += value("named", 1) - value("routine", 0)
    assert out["bounds"] == [lower / 64, upper / 64]
    path = PAPER / "continuity-paths.json"
    text = json.dumps(summary, sort_keys=True, indent=2) + "\n"
    if save and not path.exists():
        path.write_text(text)
    assert load("continuity-paths") == summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--plan", action="store_true")
    a = p.parse_args()
    if a.plan:
        print("Matched scheduled readers", len(queue()) * 2)
    else:
        check(a.write)
