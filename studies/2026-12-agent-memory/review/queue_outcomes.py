"""Compose three actual downstream jobs with exact counterfactual sharing across policies."""

import itertools
import math
from collections import Counter
from statistics import fmean

from queue_frame import DOMAINS, DROP, FOLDERS, HA, LABELS, NO, OPTIONS, TIMES
from sensitivity import group_check
from verify import infer

EMPTY = "clear"
UNCHANGED = "existing"
ALL = "all"
BASIC = [EMPTY, *FOLDERS]
METRICS = [
    "ok",
    "jobs",
    "errors",
    "anywrong",
    "hold",
    "format",
    "bad",
    "old",
    "out",
    "ask",
    "read_in",
    "writes",
    "retired",
    *FOLDERS,
]
PRIMARY = {
    "capture": ("uniform", "standard"),
    "wording": ("standard", "clarified"),
    "upkeep": ("renew", "standard"),
}


def resolve(stage, action):
    if action == NO:
        return EMPTY if stage == "capture" else UNCHANGED
    if action == DROP:
        return EMPTY
    return action


def select(k, stage, regime, batch, prior):
    assert batch != UNCHANGED or stage == "upkeep"
    branches = []
    for f in FOLDERS:
        if batch in (f, ALL):
            choice = "current"
        elif batch == UNCHANGED and f == prior:
            choice = "obsolete"
        else:
            choice = "archive"
        if regime == "partial" and f == HA:
            choice = {"archive": "gap", "current": "preserve", "obsolete": "past"}[choice]
        branches.append((k, f, choice))
    return branches


def evaluate(branches, answers):
    if any(v not in answers for v in branches):
        return
    entries = [answers[v] for v in branches]

    def total(key):
        return sum(r[key] for r in entries)

    return dict(
        ok=int(total("resolved") == 3),
        jobs=total("resolved"),
        errors=total("wrong"),
        anywrong=int(total("wrong") > 0),
        hold=total("hold"),
        format=sum(r["status"] in ("format", "capped") for r in entries),
        bad=sum(r["state"] == "unusable" for r in entries),
        old=total("old"),
        out=total("output"),
        read_in=total("input"),
        **{k[1]: r["resolved"] for k, r in zip(branches, entries)},
    )


def operations(stage, batch, prior):
    if batch == UNCHANGED:
        return "leave"
    if batch == EMPTY:
        return "retire" if stage == "upkeep" else "skip"
    if batch == ALL:
        return "all"
    if stage == "capture":
        return "add"
    return "correct" if batch == prior else "move"


def mix(reports):
    if not all(reports):
        return
    if len(reports) == 1:
        return reports[0].copy()
    return {k: fmean(r[k] for r in reports) for k in METRICS}


def policy(k, item, stage, decisions):
    options = [*BASIC] + ([UNCHANGED] if stage == "upkeep" else [])
    rules = {v: [v] for v in options + [ALL]}
    rules["uniform"] = list(FOLDERS)
    if stage == "upkeep":
        rules["renew"] = [item["prior"]]
    costs = {}
    for label in LABELS:
        agent = decisions.get((k, stage, label))
        for field in ("action", "single", "reverse"):
            name = label + ("" if field == "action" else "_" + field)
            rules[name] = [resolve(stage, agent[field])] if agent else []
            if agent:
                costs[name] = agent["tokens"] if field == "action" else agent[field + "_tokens"]
    return options, rules, costs


def compose(k, item, stage, regime, decisions, answers):
    prior = item["prior"] if stage == "upkeep" else ""
    choices, rules, costs = policy(k, item, stage, decisions)
    tasks = {v: select(k, stage, regime, v, prior) for v in choices + [ALL]}
    grades = {v: evaluate(paths, answers) for v, paths in tasks.items()}
    for name, r in grades.items():
        if r:
            assert r["jobs"] + r["errors"] + r["hold"] + r["format"] + r["bad"] == 3
            r.update(
                ask=0,
                writes=3 if name == ALL else int(name in FOLDERS),
                retired=int(stage == "upkeep" and name != UNCHANGED),
            )
    if all(grades[v] for v in choices):
        # Use canonical action order for ties. Never feed this choice to the writer.
        rules["best"] = [
            max([resolve(stage, v) for v in OPTIONS[stage]], key=lambda x: grades[x]["ok"])
        ]
    else:
        rules["best"] = []
    out = []
    for label, cells in rules.items():
        r = mix([grades[v] for v in cells]) if cells else None
        if r:
            r["ask"] = costs.get(label, 0)
        mark = cells[0] if len(cells) == 1 else "mixed" if cells else ""
        out.append(
            dict(
                id=k,
                domain=item["domain"],
                regime=regime,
                stage=stage,
                prior=prior,
                policy=label,
                batch=mark,
                action=operations(stage, mark, prior) if len(cells) == 1 else mark,
                **(r or {}),
            )
        )
    return out, choices, rules, tasks


def extremes(tasks, choices, a, b, answers):
    """Bound all-success differences jointly, even with shared missing programs."""
    unknown = list(
        dict.fromkeys(
            c for v in (a or choices) + (b or choices) for c in tasks[v] if c not in answers
        )
    )
    low, high = 1, -1
    for values in itertools.product((0, 1), repeat=len(unknown)):
        z = dict(zip(unknown, values))

        def ok(v):
            return int(all(z[c] if c in z else answers[c]["resolved"] for c in tasks[v]))

        possibilities = [] if a and b else [ok(x) for x in choices]
        left = mean0(a, ok) if a else 0
        right = mean0(b, ok) if b else 0
        low = min(low, (right if b else min(possibilities)) - (left if a else max(possibilities)))
        high = max(high, (right if b else max(possibilities)) - (left if a else min(possibilities)))
    return low, high


def mean0(seq, f):
    return sum(f(x) for x in seq) / len(seq)


def compare(jobs, a, b, bounds, alpha):
    paired = [(v[a], v[b]) for v in jobs if "ok" in v[a] and "ok" in v[b]]
    n = len(paired)
    answer = dict(
        n=n,
        left=a,
        right=b,
        range=[fmean(z) for z in zip(*bounds)],
        same=sum(x["batch"] == y["batch"] for x, y in paired),
    )
    if not n:
        return answer
    delta = [y["ok"] - x["ok"] for x, y in paired]
    if len(delta) == 1:
        answer["single_difference"] = delta[0]
    assert min(delta) >= -1 and max(delta) <= 1
    answer["net"] = {k: fmean(y[k] - x[k] for x, y in paired) for k in METRICS}
    answer["wins"] = sum(x > 0 for x in delta)
    answer["losses"] = sum(x < 0 for x in delta)
    answer["tied"] = n - answer["wins"] - answer["losses"]
    if n == len(jobs):
        assert all(abs(b - fmean(delta)) < 1e-12 for b in answer["range"])
    domains = [x["domain"] for x, y in paired]
    if len(set(domains)) > 1:
        answer["groups"] = group_check(delta, domains)
    if n >= 2:
        detail = infer(delta, alpha)
        if a == "uniform":
            del detail["sign_flip"]
        else:
            u, v = answer["wins"], answer["losses"]
            p = min(1, 2 * sum(math.comb(u + v, i) for i in range(min(u, v) + 1)) / 2 ** (u + v))
            assert abs(p - detail["sign_flip"]) < 1e-10
        answer["estimate"] = detail
    return answer


def stats(jobs):
    by = {}
    for name in jobs[0]:
        rows = [v[name] for v in jobs]
        measured = [v for v in rows if "ok" in v]
        stats = dict(
            n=len(measured),
            decisions=Counter(v["batch"] for v in rows),
            activity=Counter(v["action"] for v in rows),
        )
        if measured:
            stats["total"] = {k: math.fsum(r[k] for r in measured) for k in METRICS}
            stats["mean"] = {k: stats["total"][k] / len(measured) for k in METRICS}
            stats["domains"] = {
                d: [
                    len(group),
                    math.fsum(x["ok"] for x in group),
                    math.fsum(x["jobs"] for x in group),
                    math.fsum(x["errors"] for x in group),
                ]
                for d in DOMAINS
                if (group := [r for r in measured if r["domain"] == d])
            }
        by[name] = stats
    return by


def results(base, decisions, answers):
    tables = {}
    reports = []
    for stage, regime in itertools.product(OPTIONS, TIMES):
        jobs = []
        bounds = {n: [] for n in PRIMARY if (n == "upkeep") == (stage == "upkeep")}
        for k, item in base.items():
            rows, choices, rules, tasks = compose(k, item, stage, regime, decisions, answers)
            reports.extend(rows)
            d = {r["policy"]: r for r in rows}
            jobs.append(d)
            for n in bounds:
                a, b = PRIMARY[n]
                if "ok" in d[a] and "ok" in d[b]:
                    bounds[n].append([d[b]["ok"] - d[a]["ok"]] * 2)
                else:
                    bounds[n].append(extremes(tasks, choices, rules[a], rules[b], answers))
        table = dict(values=stats(jobs))
        table["comparisons"] = {
            n: compare(jobs, *PRIMARY[n], limits, 0.05 / 3 if regime == "partial" else 0.05)
            for n, limits in bounds.items()
        }
        all_actions = [
            sorted(set(r[v]["ok"] for v in choices))
            for r in jobs
            if all("ok" in r[v] for v in choices)
        ]
        table["variation"] = dict(
            n=len(all_actions),
            all_fail=all_actions.count([0]),
            all_pass=all_actions.count([1]),
            informative=all_actions.count([0, 1]),
        )
        tables[stage + "_" + regime] = table
    return tables, reports
