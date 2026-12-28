"""Audit adjacent states, repeated tests, environment changes and review cost."""

import argparse
import csv
import io
import json
from collections import Counter

from sequence_frame import verify
from threads import check
from verify import records

QUEUES = ("direct", "linked", "raised", "changed", "new", "pending", "unresolved")
UNMEASURED = {"unsafe", "unavailable", "timeout"}


def table(name, seq, write):
    out = io.StringIO()
    fields = list(dict.fromkeys(k for r in seq for k in r))
    w = csv.DictWriter(out, fields, lineterminator="\n")
    w.writeheader()
    w.writerows(seq)
    check("sequence-" + name + ".csv", out.getvalue(), write)


def compare(frame, series, outcomes):
    states = {(v["head"], code): v for code, rr in series.items() for v in rr}
    for r in records("after-history") + records("after-interfaces"):
        if "mode" in r:
            phase = r["mode"]
            if phase not in ("landing", "before"):
                continue
            old = [v["status"] for v in r["runs"]]
            env = frame[r["id"]]["environment"]
        else:
            phase = r["phase"]
            if phase not in ("integration", "opening", "previous", "transition"):
                continue
            old = r["results"]
            env = r["environment"]
        code = r["number"] * (-1 if r.get("kind") == "adapted" else 1)
        key = r["rev"], code
        o = outcomes[key]
        here = states[key]["environment"]
        if phase not in ("previous", "transition"):
            assert here == env
        tests = [o["first"]] + ([o["second"]] if o["second"] else [])
        yield dict(
            head=key[0],
            code=code,
            id=r["id"],
            stage=phase,
            older_venv=env[-1],
            venv=here[-1],
            same_runtime=int(env == here),
            old1=old[0],
            old2=old[1],
            primary=o["first"],
            repeat=o["second"],
            consistent=int(len(set(old + tests)) == 1),
        )


def serial(o, e):
    return "/".join(o["cross"].get(tuple(e), []))


def classify(a, b, left, right):
    change = a["first"] != b["first"]
    shift = left != right
    if {a["first"], b["first"]} & UNMEASURED:
        return "unmeasured"
    if not (change or shift):
        return "stable"
    assert a["second"] and b["second"]
    if a["second"] != a["first"] or b["second"] != b["first"]:
        return "disagree"
    if shift:
        if (
            a["cross"][tuple(right)] != [a["first"]] * 2
            or b["cross"][tuple(left)] != [b["first"]] * 2
        ):
            return "environment"
    if not change:
        return "runtime_only"
    if a["first"] == "pass":
        return "departure"
    if b["first"] == "pass":
        return "recovery"
    return "other_nonpass"


def follow(series, targets, queues, outcomes):
    """A code below zero is a separate, previously adapted specification."""
    for code, chain in series.items():
        n = abs(code)
        assert targets[n]["landing"] == chain[0]["head"]
        for i, t in enumerate(chain):
            head = t["head"]
            here = outcomes[head, code]
            item = dict(
                code=code,
                id=targets[n]["id"],
                project=t["repo"],
                gap=i,
                step=t["step"],
                parent=t["parent"],
                head=head,
                version=t["environment"][-1],
                first=here["first"],
                second=here["second"],
            )
            assert t["step"] == targets[n]["end"] + i and n in t["active"]
            if i == 0:
                assert here["second"]
                yield dict(**item, event="landing")
                continue
            last = chain[i - 1]
            assert last["head"] == t["parent"]
            then = outcomes[last["head"], code]
            old, new = last["environment"], t["environment"]
            event = classify(then, here, old, new)
            yield dict(
                **item,
                event=event,
                prior=then["first"],
                prior_repeat=then["second"],
                old_version=old[-1],
                changed_env=int(old != new),
                parent_cross=serial(then, new),
                child_cross=serial(here, old),
                **queues[head, n],
            )


def summarize(seq):
    paid = [r for r in seq if r["gap"]]
    changed = [r for r in paid if r["event"] == "departure"]
    result = dict(
        states=len(seq),
        transitions=len(paid),
        integrations=len({r["head"] for r in paid}),
        decisions=len({abs(r["code"]) for r in seq}),
        tests=Counter(r["first"] for r in seq),
        execution_limits=sum(r["first"] in UNMEASURED for r in seq),
        events=Counter(r["event"] for r in seq),
        landing=Counter(r["first"] for r in seq if not r["gap"]),
        repeats=sum(bool(r["second"]) for r in seq),
        disagreement=sum(bool(r["second"]) and r["second"] != r["first"] for r in seq),
        shifted=sum(r["changed_env"] for r in paid),
        departures=Counter(r["first"] for r in changed),
        choices_leaving=len({abs(r["code"]) for r in changed}),
        choices_with_nonpass=len({abs(r["code"]) for r in seq if r["first"] != "pass"}),
        changed_steps=len({r["head"] for r in changed}),
        queues={},
    )
    for key in QUEUES:
        flagged = [r for r in paid if r[key]]
        result["queues"][key] = dict(
            reviews=len(flagged),
            steps=len({r["head"] for r in flagged}),
            decisions=len({abs(r["code"]) for r in flagged}),
            departures=sum(r["event"] == "departure" for r in flagged),
            recoveries=sum(r["event"] == "recovery" for r in flagged),
            nonpass=sum(r["first"] not in UNMEASURED | {"pass"} for r in flagged),
        )
    result["queues"]["joint"] = Counter(f"{r['direct']}/{r['raised']}" for r in paid)
    return result


def analysis(frame, targets, series, queues, outcomes, write):
    comparisons = list(compare(frame, series, outcomes))
    assert len(comparisons) == 464 + 4 + 45 + 20
    seq = list(follow(series, targets, queues, outcomes))
    assert len(seq) == len(outcomes)
    raw = [r for r in seq if r["code"] > 0]
    alt = [r for r in seq if r["code"] < 0]
    mixed = [r for r in seq if r["code"] < 0 or -r["code"] not in series]
    assert len(raw) == len(mixed) == 22237 and len(alt) == 3441
    events = [
        r
        for r in seq
        if r["event"] not in ("stable", "landing") or (r["second"] and r["first"] != r["second"])
    ]
    summary = {
        key: summarize(group)
        for key, group in [("original", raw), ("alternatives", alt), ("mixed", mixed)]
    }
    summary["prior_checks"] = dict(
        n=len(comparisons),
        mismatches=sum(not x["consistent"] for x in comparisons),
        shared_env=sum(x["same_runtime"] for x in comparisons),
    )
    summary["programs"] = {
        code: summarize([r for r in seq if r["code"] == code]) for code in sorted(series)
    }
    summary["projects"] = {
        name: summarize([r for r in raw if r["project"] == name])
        for name in sorted({r["project"] for r in raw})
    }
    table("events", events, write)
    table("alignment", comparisons, write)
    check("sequence-results.json", json.dumps(summary, sort_keys=True, indent=2) + "\n", write)
    print(summary["prior_checks"])
    for label in ("original", "alternatives", "mixed"):
        r = summary[label]
        print(label, r["states"], r["tests"], r["events"], r["disagreement"])
    return summary


def self_test():
    a, b = ["fresh", "3.9.25"], ["fresh", "3.12.14"]

    def make(v, alternate):
        return dict(first=v, second=v, cross={tuple(alternate): [v, v]})

    x, y = make("pass", b), make("fail", a)
    assert classify(x, y, a, b) == "departure" and classify(y, x, b, a) == "recovery"
    x["cross"][tuple(b)][0] = "ImportError"
    assert classify(x, y, a, b) == "environment"
    y["second"] = "pass"
    assert classify(x, y, a, b) == "disagree"
    assert classify(x, x, a, a) == "stable"
    assert classify(x, make("timeout", a), a, b) == "unmeasured"


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--test", action="store_true")
    a = cli.parse_args()
    self_test()
    if not a.test:
        analysis(*verify("all"), a.write)
