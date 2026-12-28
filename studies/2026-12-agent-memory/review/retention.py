"""Replay transfer policies on four recorded responses per issue, without refitting."""

import argparse
import json
from itertools import accumulate, combinations
from statistics import fmean

from threads import check
from ticket_paths import emit_table, observe
from tickets import clean, measure, weighted
from triage_cost import RATES, UNITS
from unmarked import analysis, design
from verify import records, rows

ACTIONS = ("absent", "available", "preserved", "linked")
WINDOWS = {"all": 114, "1d": 55, "7d": 40, "30d": 27, "90d": 19, "never": 0}
NOTES = ("preserved", "linked")


def register():
    calendar = {r["id"]: r for r in records("triage")}
    jobs = list(design())
    for job in jobs:
        k = job["id"]
        w = job["writer"]
        r = calendar[k]
        age = r["opened"] - r["last"]
        assert 0 < age == int(w["age"]) <= r["opened"] - r["first"] == int(w["lead"])
        assert int(w["source_tokens"]) == r["tokens"] > 0
        assert bool(int(w["memo_tokens"])) == (not bool(int(w["abstain"])))
        job["age"] = age
    jobs.sort(key=lambda j: (-j["age"], j["id"]))
    for window, n in WINDOWS.items():
        if window.endswith("d"):
            assert [j for j in jobs if j["age"] >= 86400 * int(window[:-1])] == jobs[:n]
    assert len(calendar) == len(jobs) == WINDOWS["all"]
    return jobs


def policy(jobs, records_by_id, n, arm):
    # Only the transferring jobs have an action. The other jobs are unchanged.
    return [
        (
            job["fallback"].get(action, action),
            records_by_id.get((job["id"], action)),
            job["writer"] if action in NOTES else None,
        )
        for i, job in enumerate(jobs)
        for action in [arm if i < n else "available"]
    ]


def price(row, key):
    return 0 if row is None else weighted(row, key) if key in RATES else int(row[key])


def total(items, key):
    # Sum integer token counts first so interpreter-specific float summation
    # cannot change the serialized aggregate.
    if key in RATES:
        return weighted({k: sum(price(r, k) for r in items) for k in UNITS}, key)
    return sum(price(r, key) for r in items)


def report(values):
    present = [r for _, r, _ in values if r]
    stats = dict(
        observations=len(present),
        correct=sum(r["resolved"] for r in present),
        repeated=sum(r["double"] for r in present),
    )
    for key in ("pre_discussion", "pre_thread", "pre_handoff", "pre_target"):
        stats[key] = dict(
            delivered=sum(r[key] or 0 for r in present),
            observed=sum(r[key] is not None for r in present),
        )
    for key in (*UNITS, *RATES):
        stats[key] = dict(
            readers=total(present, key) if len(present) == len(values) else None,
            writers=total([w for _, _, w in values], key),
        )
    return stats


def difference(x, y):
    assert len(x) == len(y)
    lo = hi = 0
    observed = []
    shift = {key: [] for key in RATES}
    for (a, r, w), (b, s, v) in zip(x, y):
        if a == b:
            assert (r is None) == (s is None)
            if r:
                assert r["session_hash"] == s["session_hash"]
        else:
            for factor, obj in [(1, r), (-1, s)]:
                if not obj or obj["unclear"]:
                    lo += min(0, factor)
                    hi += max(0, factor)
                else:
                    lo += factor * obj["resolved"]
                    hi += factor * obj["resolved"]
        if a == b or (r and s):
            observed.append(0 if a == b else r["resolved"] - s["resolved"])
            for key in RATES:
                reading = 0 if a == b else price(r, key) - price(s, key)
                shift[key].append(reading + price(w, key) - price(v, key))
    gains = observed.count(1)
    losses = observed.count(-1)
    missing = len(x) - len(observed)
    assert lo <= gains - losses - missing <= gains - losses + missing <= hi
    return dict(
        known=len(observed),
        gains=gains,
        losses=losses,
        net=sum(observed) if not missing else None,
        range=[lo, hi],
        costs={k: measure(v) for k, v in shift.items()} if not missing else None,
    )


def scenario(jobs, obs, n):
    boundary = jobs[:n]
    policies = {arm: policy(jobs, obs, n, arm) for arm in ACTIONS}
    summaries = {arm: report(v) for arm, v in policies.items()}
    effects = {}
    for a, b in combinations(ACTIONS, 2):
        diff = difference(policies[b], policies[a])
        effects[b + "-" + a] = diff
        if all(summaries[k]["observations"] == len(jobs) for k in [a, b]):
            assert diff["net"] == summaries[b]["correct"] - summaries[a]["correct"]
            for rate in RATES:
                spent = sum(summaries[b][rate].values()) - sum(summaries[a][rate].values())
                assert abs(diff["costs"][rate]["mean"] * len(jobs) - spent) < 1e-5
    return dict(
        affected=n,
        projects=len({r["project"] for r in boundary}),
        writers=sum(1 - int(r["writer"]["abstain"]) for r in boundary),
        notes=sum(int(r["writer"]["memo_tokens"]) for r in boundary),
        files=sum(int(r["writer"]["source_tokens"]) for r in boundary),
        policies=summaries,
        differences=effects,
    )


def dynamic(changes, fn):
    """Consider both possibilities for each issue at every feasible count of absent files."""
    partial = [0]
    for kept, lost in changes:
        stay = [x + kept for x in partial]
        move = [x + lost for x in partial]
        partial = [stay[0]] + [fn(x, y) for x, y in zip(stay[1:], move)] + [move[-1]]
    return partial


def envelope(changes):
    n = len(changes)
    start = sum(a for a, _ in changes)
    shifts = [b - a for a, b in changes]

    def path(order):
        return list(accumulate(order, initial=start))

    greatest = path(sorted(shifts, reverse=True))
    least = path(sorted(shifts))
    assert least == dynamic(changes, min) and greatest == dynamic(changes, max)
    for n_lost, calendar in enumerate(path(shifts)):
        expected = start + n_lost * fmean(shifts)
        low, high = least[n_lost], greatest[n_lost]
        assert low <= calendar <= high and low - 1e-8 <= expected <= high + 1e-8
        assert -n <= low <= high <= n
        yield dict(
            absent=n_lost, ordered=calendar, uniform=round(expected, 9), lower=low, upper=high
        )


def curves(jobs, obs, calendars):
    if not all((r["id"], a) in obs for r in jobs for a in ACTIONS):
        return []
    rows_out = []
    for metric in ["resolved", "double"]:
        for always in [True, False]:
            changes = []
            for job in jobs:
                row = {a: obs[job["id"], a][metric] for a in ACTIONS}
                changes.append(
                    (
                        row["linked"] - row["available"] if always else 0,
                        row["preserved"] - row["absent"],
                    )
                )
            series = list(envelope(changes))
            if not always:
                for name, n in WINDOWS.items():
                    stats = calendars[name]["policies"]
                    k = "correct" if metric == "resolved" else "repeated"
                    assert series[n]["ordered"] == stats["preserved"][k] - stats["absent"][k]
            rows_out.extend(
                dict(grade=metric, write="all" if always else "affected", **s) for s in series
            )
    assert len(rows_out) == 4 * (len(jobs) + 1)
    return rows_out


def assess(jobs, seq):
    obs = {(r["id"], r["arm"]): r for r in seq}
    assert len(obs) == len(seq)
    for j in jobs:
        for a, b in j["fallback"].items():
            r, s = (obs.get((j["id"], v)) for v in [a, b])
            assert (r is None and s is None) or r["session_hash"] == s["session_hash"]
    cal = {name: scenario(jobs, obs, n) for name, n in WINDOWS.items()}
    compare = analysis(jobs, obs, "file", {"preserved": 1, "available": -1})
    diff = cal["all"]["differences"]["preserved-available"]
    assert diff["known"] == compare["n"]
    assert diff["range"] == [round(x * len(jobs)) for x in compare["uncertain"]]
    if compare["n"]:
        event = compare["observed"]
        assert (diff["gains"], diff["losses"]) == (event["wins"], event["losses"])
    return clean(dict(compared=compare, calendar=cal)), curves(jobs, obs, cal)


def synthetic(jobs):
    # Exhaustive subset check on a small example including an interaction of two.
    v = [(1, 0), (-1, 1), (0, 0), (1, -1), (0, 1), (-1, 0), (1, 1)]
    for row in envelope(v):
        k = row["absent"]
        totals = [sum(x[i in s] for i, x in enumerate(v)) for s in combinations(range(len(v)), k)]
        assert min(totals) == row["lower"] and max(totals) == row["upper"]
        assert abs(fmean(totals) - row["uniform"]) < 1e-8
    from random import Random

    rng = Random(9521)
    seq = []
    for j in jobs:
        group = {}
        for a in ACTIONS:
            score = rng.randrange(2)
            r = dict(
                id=j["id"],
                arm=a,
                session_hash=j["id"] + a,
                unclear=int(rng.random() < 0.03),
                resolved=score,
                double=int(score and rng.random() > 0.03),
                pre_handoff=None,
                pre_thread=1,
                pre_target=0,
                pre_discussion=0,
                choice=0,
                selector=1,
                **{k: rng.randrange(1000) for k in UNITS},
            )
            if a in j["fallback"]:
                r = dict(group[j["fallback"][a]], arm=a)
            group[a] = r
        seq.extend(group.values())
    for x in [seq, seq[:224], []]:
        study, order = assess(jobs, x)
        assert bool(order) == (len(seq) == len(x))
        if not x:
            assert study["calendar"]["all"]["differences"]["preserved-absent"]["range"] == [
                -109,
                109,
            ]
            assert study["calendar"]["never"]["differences"]["preserved-available"]["range"] == [
                0,
                0,
            ]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--inputs", action="store_true")
    args = p.parse_args()
    original = list(design())
    schedule = register()
    synthetic(schedule)
    if args.inputs:
        print("Checked calendar and artificial assignments")
    else:
        sessions, _ = observe(original, records("unmarked-returns"), rows("unmarked-repairs"))
        result, order = assess(schedule, sessions)
        check("retention.json", json.dumps(result, sort_keys=True, indent=2) + "\n", args.write)
        if order:
            emit_table("retention", order, args.write)
        print("Retention policies", len(order), result["compared"].get("main"))
