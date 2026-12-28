"""Show all nine choices on the same history, including an independently chosen probe."""

from collections import Counter
from itertools import chain

from review.ratify_frame import signature
from review.receipt_frame import ARMS, ORDERS, N, message, population, verify_display


def show(lines, read, contents):
    prompts = {d["id"]: d for d in lines("receipts-packets")}
    tests = {d["id"]: d for d in lines("receipts-checks")}
    supplied = chain(lines("receipts-evidence-1"), lines("receipts-evidence-2"))
    evidence = {(d["id"], d["arm"]): d for d in supplied}
    cases = {(d["id"], d["arm"]): d for d in read("receipts-sessions")}
    wires = {(d["id"], d["arm"]): d for d in read("receipts-wire")}
    assert len(cases) == len(evidence) == len(wires) == N * len(ARMS)
    report = contents("receipts-results")["summaries"]
    tasks = []
    for key, assignment in population().items():
        d = prompts[key]
        verify_display(assignment, d)
        values = tests[key]
        target = values["amended"]
        today = values["original"]
        before = values["after"]
        probe = next(i for i, (v, u) in enumerate(zip(today, before)) if v[target] != u[target])
        display = cases[key, ARMS[0]]["display"]
        outputs = {}
        for arm in ARMS:
            obs = evidence[key, arm]
            s = cases[key, arm]
            w = wires[key, arm]
            assert display == s["display"] and s["request_hash"] == signature(
                message(d, arm, display)
            )
            assert s["receipt"] == obs["receipt"] and s["response"] == obs["response"]
            assert w["strict"] == s["resolved"] and w["probes"] == "72"
            wire = None
            if int(s["form"]):
                answers = obs["observations"]
                assert len(answers) == 72 and not int(s["unstable"])
                wire = answers[probe]["wire"]
                if s["state"] == "right":
                    assert wire == today[probe]
                if s["state"] == "earlier":
                    assert wire == before[probe]
            outputs[arm] = dict(
                state=s["state"],
                wire=wire,
                old=int(s["older_field"]),
                new=int(s["current_field"]),
                scaled=int(w["alternative"]),
                tokens=[int(s["input"]), int(s["output"])],
            )
        tasks.append(
            dict(
                id=key,
                domain=d["domain"],
                name=d["account"][0],
                display=display,
                code=d["keys"],
                revised=target,
                probe=probe + 1,
                observed=values["inputs"][probe],
                july=before[probe],
                october=today[probe],
                outcomes=outputs,
                old=d["july"],
                latest=d["expired"],
                others=d["retained"],
                stale=d["old"],
                record=d["confirmed"],
                copy=d["quote"],
            )
        )
    reports = {}
    for group in ("all", *ORDERS):
        jobs = [t for t in tasks if group in ("all", t["display"])]
        data = report[group]
        assert data["planned"] == len(jobs)
        for arm in ARMS:
            x = data["arms"][arm]
            assert x["states"] == Counter(t["outcomes"][arm]["state"] for t in jobs)
            assert all(
                x[k] == sum(t["outcomes"][arm]["tokens"][j] for t in jobs)
                for j, k in enumerate(("input", "output"))
            )
        samples = {}
        for key, x in data["comparisons"].items():
            assert x["cells"] == Counter(
                "".join(
                    str(int(t["outcomes"][x[k]]["state"] == "right")) for k in ("left", "right")
                )
                for t in jobs
            )
            samples[key] = {k: x[k] for k in ("left", "right", "estimate", "cells")}
        reports[group] = dict(arms=data["arms"], pairs=samples)
    return dict(jobs=tasks, groups=reports)
