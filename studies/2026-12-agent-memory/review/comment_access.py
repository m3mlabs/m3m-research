"""Did a reader actually get information specific to a later code choice?"""

import argparse
import json
from collections import Counter

from available import audit, contrasts, count, paths, ratings_by_id
from threads import check
from ticket_paths import emit_table
from unmarked import ARMS, BASE
from verify import records

METRICS = ("choice", "selector", "resolved", "double")
PAIRS = {
    "lost": ("preserved", "absent"),
    "kept": ("linked", "available"),
    "source": ("available", "absent"),
    "source_with_note": ("linked", "preserved"),
}


def direct(r):
    return r["handoff"] == "D" and r["request"] != "D"


def mask(cases):
    assert sum(map(direct, cases.values())) == 14
    assert all(r["discussion"] == "D" for r in cases.values() if direct(r))
    return {k: ("extra" if direct(r) else "others") for k, r in cases.items()}


def material(cases):
    physical = records("unmarked-returns")
    judged = audit(cases, physical, "comment", BASE)
    detail = {r["session"]: r for r in physical}
    assert len(detail) == len(physical)
    seen = set()
    groups = mask(cases)
    for r in paths(physical, cases, judged, "unmarked", BASE):
        k, a = r["id"], r["arm"]
        assert a in ARMS and (k, a) not in seen
        seen.add((k, a))
        actual = detail[r["session"]]
        events = [e for e in actual["returns"] if e["before"] and not e.get("failed")]
        mode = {}
        for name in ("automatic", "explicit"):
            mode[name] = int(any(e.get(name) == "whole" for e in events))
        if r["timing"]:
            assert (any(mode.values()) and cases[k]["handoff"] == "D") == bool(r["handoff"])
        if a in ("absent", "preserved"):
            assert not r["discussion"] and not r["comment"]
        statuses = ("no_attempt" if not r["attempted"] else "known") if r["timing"] else "unknown"
        yield dict(r, subset=groups[k], boundary=statuses, **mode)


def shift(pairs, metric):
    outcome = Counter((a[metric], b[metric]) for a, b in pairs)
    assert set(outcome) <= {(0, 0), (0, 1), (1, 0), (1, 1)}
    n = len(pairs)
    return dict(
        n=n,
        gain=outcome[1, 0],
        loss=outcome[0, 1],
        both=outcome[1, 1],
        neither=outcome[0, 0],
        delta=outcome[1, 0] - outcome[0, 1],
    )


def compare(size, pairs):
    outcome = {metric: shift(pairs, metric) for metric in METRICS}
    outcome.update(
        missing=size - len(pairs),
        n=size,
        unstable=sum(a["disagree"] or b["disagree"] for a, b in pairs),
        inconclusive=sum(a["choice_unclear"] or b["choice_unclear"] for a, b in pairs),
    )
    return outcome


def receipt(pairs):
    report = {}
    for key, pre in (("strict", ""), ("reviewed", "revised_")):
        row = contrasts(pairs, pre)
        new = [(a, b) for a, b in pairs if a[pre + "only"] and not b[pre + "ordinary"]]
        assert row["new"]["n"] == len(new)
        complete = [(a, b) for a, b in new if not (a["clipped"] or b["clipped"])]
        row["unclipped"] = compare(len(complete), complete)
        row["clipped_either"] = len(new) - len(complete)
        row["cases"] = [a["number"] for a, b in new]
        row["intact"] = [a["number"] for a, b in complete]
        report[key] = row
    return report


def summary(keys, obs):
    report = {}
    for name, (plus, minus) in PAIRS.items():
        match = [
            (obs[k, plus], obs[k, minus]) for k in keys if (k, plus) in obs and (k, minus) in obs
        ]
        row = compare(len(keys), match)
        if plus in BASE and BASE[plus] == minus:
            timed = [(a, b) for a, b in match if a["timing"] and b["timing"]]
            row["matched"] = receipt(timed)
            row["edits"] = receipt([(a, b) for a, b in timed if a["attempted"] and b["attempted"]])
        report[name] = row
    for a in ARMS:
        available = [obs[k, a] for k in keys if (k, a) in obs]
        timed = [r for r in available if r["timing"]]
        summary = count(timed)
        summary.update({f: sum(r[f] for r in timed) for f in ("automatic", "explicit", "double")})
        report[a] = dict(
            known=summary,
            observed=count(available),
            missing=len(keys) - len(available),
            readings=Counter(r["judgment"] for r in timed if r["card"]),
            boundary=Counter(r["boundary"] for r in available),
        )
    full = [k for k in keys if all((k, a) in obs for a in ARMS)]
    both = dict(n=len(full), missing=len(keys) - len(full))
    for metric in METRICS:
        joint = Counter()
        delta = 0
        for k in full:
            a, b, c, d = (obs[k, arm][metric] for arm in ARMS)
            joint[f"{b - a}/{d - c}"] += 1
            delta += (b - a) - (d - c)
        both[metric] = dict(net=delta, paired=joint)
    report["paired"] = both
    return report


def evidence(cases, seq, sessions):
    outcomes = {(r["id"], r["arm"]): r for r in sessions if r["id"] in cases}
    assert len(outcomes) == len(seq) and not any(x["reuse"] for x in outcomes.values())
    for r in seq:
        x = outcomes[r["id"], r["arm"]]
        assert r["session"] == x["session_hash"]
        for k in ("disagree", "double", "unclear", "edited"):
            r[k] = int(x[k])
        assert r["choice"] == int(x["choice"]) and r["resolved"] == int(x["resolved"])
        assert bool(r["card"]) == (bool(r["timing"]) and not r["ordinary"])
        if r["judgment"] == "D":
            assert r["revised_ordinary"] == 1 and not r["revised_only"]
        if r["card"]:
            assert r["clipped"] in (0, 1)
        assert r["attempted"] == int(int(x["attempts"]) > 0)


def report(cases, seq):
    obs = {(r["id"], r["arm"]): r for r in seq}
    assert len(obs) == len(seq)
    subgroups = mask(cases)
    out = {}
    for name in ("all", "extra", "others"):
        keys = [k for k in cases if name == "all" or subgroups[k] == name]
        out[name] = summary(keys, obs)
    for k in PAIRS:
        for metric in METRICS:
            for field, value in out["all"][k][metric].items():
                assert value == sum(out[group][k][metric][field] for group in ("extra", "others"))
    return out


def main():
    from verify import rows

    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    cases = ratings_by_id()
    seq = list(material(cases))
    evidence(cases, seq, rows("unmarked-sessions"))
    out = report(cases, seq)
    if seq:
        emit_table("comment-choices", seq, args.write)
    check("comment-results.json", json.dumps(out, indent=2, sort_keys=True) + "\n", args.write)
    for part, stats in out.items():
        print(part, stats["lost"]["choice"], stats["kept"]["choice"])


if __name__ == "__main__":
    main()
