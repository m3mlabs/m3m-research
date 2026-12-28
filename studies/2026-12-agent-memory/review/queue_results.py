"""Delayed release effects for the allocation protocol. Reuses five matched reader calls."""

import argparse
import json
import math
from collections import Counter
from statistics import median

from queue_audit import audit, sessions, writer_jobs
from queue_bandit import learn
from queue_frame import AC, FOLDERS, HA, NO, OPTIONS, STATES, TIMES, plans
from queue_outcomes import BASIC, compose, evaluate, extremes, results, select
from ratification import rounded
from slate_orders import WEIGHTS
from threads import check
from ticket_paths import emit_table
from verify import rows


def report(base, w, d, answers, outputs, simulations=1000):
    values, panels = results(base, d, answers)
    sample, policy = learn(base, panels, simulations)
    costs = Counter()
    if w:
        costs.update(input=sum(r["input"] for r in w), writer=len(w))
    costs.update(
        input=sum(r["input"] for r in outputs),
        output=sum(r["output"] for r in outputs),
        reader=len(outputs),
    )
    calls = dict(queue_writer=len(w), queue_reader=len(outputs))
    groups = {}
    for stage in OPTIONS:
        for label in ("standard", "clarified"):
            records = [r for r in w if r["label"] == label and r["stage"] == stage]
            mass = [r["mass"] for r in records if r["trial"] == "first"]
            decisions = [r for r in d.values() if r["label"] == label and r["stage"] == stage]
            a = [r for r in records if r["trial"] == "again"]
            groups[stage + "_" + label] = dict(
                n=len(decisions),
                mass_min=min(mass) if mass else None,
                median=median(mass) if mass else None,
                below_half=sum(x < 0.5 for x in mass),
                repeats=len(a),
                repeated=sum(r["matching"] for r in a),
                split=sum(r["split"] for r in decisions),
                by_prior=Counter(r["prior"] + "/" + r["action"] for r in decisions),
            )
    statuses = Counter(
        f + "/" + state + "/" + row["state"] for (_, f, state), row in answers.items()
    )
    return (
        dict(
            calls=calls,
            used=costs,
            reused=len(answers) - len(outputs),
            conditional=groups,
            programs=statuses,
            unstable=sum(r["unstable"] for r in answers.values()),
            values=values,
            learning=policy,
        ),
        sample,
        panels,
    )


def stub(base, plans):
    authors = []
    choices = []
    for p in plans:
        q = dict(**p, tokens=100 + p["view"], request_hash="0" * 64)
        # The fake writer chooses the first folder listed on disk, irrespective of its menu location.
        action = AC
        mass = [0.50 if k == action else 0.08 for k in q["order"]]
        out = dict(result=dict(p=mass, logits=list(map(math.log, mass))), started=1, elapsed=1)
        choices.append(
            dict(
                assignment=q,
                weights=WEIGHTS,
                first=out,
                again=out if q["repeat"] else None,
                receipt="1" * 64,
            )
        )
        authors.append(q)
    w, ds, decisions = writer_jobs(authors, choices, synthetic=True)
    assert len(w) == 5152 and len(ds) == len(decisions) == 2560
    assert all(r["action"] == AC and not r["split"] and r["tokens"] == 201 for r in ds)
    observations = {}
    for k, item in base.items():
        for f in FOLDERS:
            for state in STATES + (["gap", "preserve", "past"] if f == HA else []):
                ok = int(state in ("archive", "current", "preserve"))
                observations[k, f, state] = dict(
                    input=15,
                    output=10,
                    wrong=1 - ok,
                    hold=0,
                    old=1 - ok,
                    resolved=ok,
                    unstable=0,
                    status="program",
                    state="right" if ok else "earlier",
                    domain=item["domain"],
                )
    return w, decisions, observations


def test(full=False):
    base, a, _ = plans()
    w, d, answers = stub(base, a)
    k = next(iter(base))
    prior = base[k]["prior"]
    grade, options, rules, tasks = compose(k, base[k], "capture", "partial", d, answers)
    values = {r["policy"]: r for r in grade}
    assert values[HA]["ok"] == 1 and values["standard"]["jobs"] == 2
    assert values["all"]["writes"] == 3 and values["standard"]["writes"] == 1
    assert values["standard"]["ask"] == 201 and values["standard_single"]["ask"] == 100
    assert values["uniform"]["ok"] == 1 / 3 and values["uniform"]["errors"] == 2 / 3
    assert len(tasks[HA]) == 3 and len(set(tasks[AC]) & set(tasks[HA])) == 1
    assert extremes(tasks, options, [HA], [HA], {}) == (0, 0)
    assert extremes(tasks, options, rules["clear"], [HA], {}) == (-1, 1)
    assert extremes(tasks, options, [AC], [], answers) == (0, 1)
    assert extremes(tasks, options, [], [HA], answers) == (0, 1)
    missing = answers.copy()
    del missing[k, HA, "preserve"]
    assert extremes(tasks, options, [AC], [HA], missing) == (0, 1)
    assert evaluate(select(k, "upkeep", "complete", "existing", prior), answers)["jobs"] == 2
    assert evaluate(select(k, "upkeep", "partial", "existing", prior), answers)["jobs"] == 1 + int(
        prior == HA
    )
    assert NO in OPTIONS["capture"] and len(TIMES) == 2 and len(BASIC) == 4
    if full:
        r, sample, rows_ = report(base, w, d, answers, [], 10)
        t = r["values"]
        assert len(sample) == 160 and len(rows_) > 30000
        assert t["capture_partial"]["variation"]["informative"] == 640
        assert t["capture_complete"]["variation"]["all_pass"] == 640
        assert t["capture_complete"]["comparisons"]["wording"]["estimate"]["sign_flip"] == 1
        assert t["upkeep_partial"]["values"]["renew"]["total"]["ok"] == sum(
            v["prior"] == HA for v in base.values()
        )
        assert r["learning"]["fitted"]["choice"] == HA and r["learning"]["reruns"] == {HA: 10}
        contrast = r["learning"]["test"][HA]["equal"]["versus"]
        assert abs(contrast["uniform"]["estimate"]["mean"] - 1 / 3) < 1e-9
        assert contrast["standard"]["estimate"]["mean"] == 0.5
        print("Simulated portfolios", len(rows_), "verified")


def main(write):
    data = sessions(audit(), write)
    m, sample, table = report(*data)
    emit_table("queue-training", sample, write)
    emit_table("queue-portfolios", [rounded(t) for t in table], write)
    check("queue-results.json", json.dumps(rounded(m), sort_keys=True, indent=2) + "\n", write)
    originals = {(r["id"], r["arm"]): r for r in rows("receipts-sessions")}
    for (k, f, state), row in data[3].items():
        if f == HA and state != "past":
            other = originals[k, state]
            assert all(
                str(row[j]) == other[j]
                for j in ("request_hash", "resolved", "status", "receipt", "state")
            )
    print(m["calls"], "shared", m["reused"], "unstable", m["unstable"])
    for name, v in m["values"].items():
        for label, h in v["comparisons"].items():
            print(name, label, h["n"], h["range"], h.get("wins"), h.get("losses"))
    print("Bandit", m["learning"]["fitted"], m["learning"]["reruns"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    test(args.test)
    if not args.test:
        main(args.write)
