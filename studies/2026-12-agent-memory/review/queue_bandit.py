"""A single batch of random exploration. The fitting function sees one reward per history."""

from collections import Counter
from itertools import product
from random import Random
from statistics import fmean

from queue_frame import DOMAINS, HA, TIMES
from queue_outcomes import BASIC
from sensitivity import group_check
from verify import infer

SEED = 460884


def enroll(cases, seed=SEED):
    rng = Random(seed)
    schedule = {}
    for name in DOMAINS[:2]:
        ids = [k for k, item in cases.items() if item["domain"] == name]
        pairs = list(product(BASIC, TIMES)) * 10
        assert len(ids) == len(pairs) == 80
        rng.shuffle(pairs)
        schedule.update(zip(ids, pairs))
    assert len(schedule) == 160 and set(Counter(schedule.values()).values()) == {20}
    # Iterate in original creation order across projects, irrespective of observed release order.
    return [(k, *schedule[k]) for k in cases if k in schedule]


def fit(log):
    """No domain, tests, alternative rewards, timestamps or coverage markers among predictors."""
    counts = {p: [0, 0] for p in BASIC}
    for arm, ok in log:
        if ok is None:
            return None
        assert ok in (0, 1)
        counts[arm][0] += 1
        counts[arm][1] += ok
    values = {a: (s + 1) / (n + 2) for a, (n, s) in counts.items()}
    return dict(choice=max(BASIC, key=values.get), counts=counts, values=values)


def policy_result(log, n):
    return fit([(r["action"], r["ok"]) for r in log[:n]])


def batch(cases, index, seed=SEED):
    return [
        dict(id=k, action=action, timeline=timeline, ok=index[k, action, timeline].get("ok"))
        for k, action, timeline in enroll(cases, seed)
    ]


def assess(test, index, action):
    grades = {}
    for version, calendar in [(s, [s]) for s in TIMES] + [("equal", TIMES)]:
        aggregate = {}
        for a in [action, "uniform", "standard", HA]:
            values = {}
            for k in test:
                tasks = [index[k, a, t] for t in calendar]
                if all("ok" in r for r in tasks):
                    values[k] = fmean(r["ok"] for r in tasks)
            aggregate[a] = values
        contrasts = {}
        for against in ["uniform", "standard", HA]:
            ids = [k for k in test if k in aggregate[action] and k in aggregate[against]]
            d = [aggregate[action][k] - aggregate[against][k] for k in ids]
            change = dict(n=len(d))
            if action == against:
                change["range"] = [0, 0]
            else:
                change["range"] = [(sum(d) + s * (len(test) - len(d))) / len(test) for s in (-1, 1)]
            if len(d) >= 2:
                eff = infer(d, 0.05)
                del eff["sign_flip"]
                change["estimate"] = eff
                labels = [test[k]["domain"] for k in ids]
                if len(set(labels)) >= 2:
                    change["groups"] = group_check(d, labels)
            contrasts[against] = change
        grades[version] = dict(
            n=len(test),
            scores={k: [len(v), sum(v.values())] for k, v in aggregate.items()},
            versus=contrasts,
        )
    return grades


def learn(base, table, sims=1000):
    index = {(r["id"], r["policy"], r["regime"]): r for r in table if r["stage"] == "capture"}
    history = batch(base, index)
    selected = {r["id"] for r in history}
    test = {k: v for k, v in base.items() if v["domain"] not in DOMAINS[:2]}
    assert (
        not set(test) & selected and len(test) == 480 and len(selected) == 160 and len(base) == 640
    )
    main = policy_result(history, 160)
    fits = {str(n): policy_result(history, n) for n in range(40, 161, 40)}
    assert fits["160"] == main
    # Freeze all estimates before computing the comparisons and optional rich-feedback reference.
    observed = Counter()
    for seed in range(SEED + 1, SEED + sims + 1):
        result = policy_result(batch(base, index, seed), 160)
        observed[result["choice"] if result else "incomplete"] += 1
    full_log = [
        (a, index[k, a, r].get("ok")) for k in base if k in selected for a in BASIC for r in TIMES
    ]
    ref = fit(full_log)
    out = {a: assess(test, index, a) for a in BASIC}
    return history, dict(
        fitted=main,
        curve=fits,
        reruns=observed,
        training_reference=ref,
        test=out,
        training=list(DOMAINS[:2]),
        held_out=list(DOMAINS[2:]),
    )
