"""Reconcile the illustrative review budgets, choice signals and the held-out policy."""

from collections import Counter, defaultdict
from math import isclose

KEYS = {
    "capture": ("capture", "clear"),
    "leave": ("upkeep", "existing"),
    "retire": ("upkeep", "clear"),
}
TERMS = ("ok", "jobs", "anywrong", "ask", "read_in", "out", "writes", "retired")
SIDES = ("complete", "partial")


def difference(x, y):
    assert abs(x - y) < max(1e-6, abs(x) * 1e-9), (x, y)


def prices(read, panels):
    result = {}
    for r in read("review-price"):
        stage, ref, test = r["stage"], r["baseline"], r["policy"]
        (name,) = [k for k, v in KEYS.items() if v == (stage, ref)]
        terms = (int(r["expiry_pct"]), int(r["penalty"]), int(r["completion"]))
        q, penalty, amount = terms
        assert q in (0, 5, 25, 50, 100) and penalty in (0, 1, 5) and amount in (50000, 200000)
        values = {}
        for k in (ref, test):
            a, b = (panels[stage + "_" + s]["values"][k]["mean"] for s in SIDES)
            values[k] = {key: ((100 - q) * a[key] + q * b[key]) / 100 for key in TERMS}
        delta = {k: values[test][k] - values[ref][k] for k in TERMS}
        for k, v in delta.items():
            difference(v, float(r[k]))
        extra = delta["read_in"] + 5 * delta["out"]
        net = amount * (delta["ok"] - penalty * delta["anywrong"]) - extra - delta["ask"]
        difference(extra, float(r["reader"]))
        difference(net, float(r["budget"]))
        key = "/".join(map(str, (name, test, *terms)))
        assert key not in result
        if r["per_pair"]:
            assert int(r["priced_folds"]) >= 1
            difference(net / values[test]["writes"], float(r["per_pair"]))
        else:
            assert not values[test]["writes"] and int(r["priced_folds"]) == 0
        result[key] = [
            float(r[k]) if r[k] else None
            for k in (
                "budget",
                "budget_low",
                "budget_high",
                "per_pair",
                "per_pair_low",
                "per_pair_high",
                "priced_folds",
            )
        ]
    assert len(result) == 720
    return result


def held_out(read, learning, programs):
    observed = read("queue-training")
    assert len(observed) == len({q["id"] for q in observed}) == 160
    active = {"clear", "acceptance", "onboarding", "handoffs"}
    counts = Counter()
    for q in observed:
        p = programs[q["id"]]
        assert p["domain"] in learning["training"] and q["action"] in active
        a, r = q["action"], q["timeline"]
        assert int(q["ok"]) == p["results"][r][a][0]
        counts[a, r] += 1
    assert len(counts) == 8 and set(counts.values()) == {20}
    for k, row in learning["curve"].items():
        for a, (n, y) in row["counts"].items():
            sample = [int(r["ok"]) for r in observed[: int(k)] if r["action"] == a]
            assert (len(sample), sum(sample)) == (n, y)
            assert isclose((1 + y) / (n + 2), row["values"][a])
    actual = learning["fitted"]["choice"]
    assert learning["curve"]["160"] == learning["fitted"]
    assert actual in active and len(learning["held_out"]) == 6
    for period, t in learning["test"][actual].items():
        for policy, (m, y) in t["scores"].items():
            scores = [
                p["results"][s][p["capture"]["standard"] if policy == "standard" else policy][0]
                for p in programs.values()
                if p["domain"] in learning["held_out"]
                for s in (SIDES if period == "equal" else [period])
            ]
            assert m == 480 and len(scores) == m * (2 if period == "equal" else 1)
            difference(sum(scores) / len(scores), y / m)


def show(read, contents):
    info = contents("queue-results")
    panels = info["values"]
    if info["calls"] != {"queue_writer": 5152, "queue_reader": 4480}:
        return {}
    assert info["reused"] == 3200
    jobs = defaultdict(lambda: dict(capture={}, upkeep={}, results={s: {} for s in SIDES}))
    for r in read("queue-portfolios"):
        k = r["id"]
        job = jobs[k]
        stage = r["stage"]
        assert r["domain"] == job.setdefault("domain", r["domain"])
        if stage == "upkeep":
            assert r["prior"] == job.setdefault("prior", r["prior"])
        action = r["policy"]
        if action in ("standard", "clarified", "renew"):
            assert job[stage].setdefault(action, r["batch"]) == r["batch"]
        if r["batch"] != action and action != "uniform":
            continue
        record = [
            float(r[x]) if action == "uniform" else int(r[x])
            for x in ("ok", "anywrong", "acceptance", "onboarding", "handoffs")
        ]
        if action != "uniform":
            assert record[0] == min(record[2:]) and record[0] + record[1] <= 1
        assert record == job["results"][r["regime"]].setdefault(action, record)
    assert len(jobs) == 640
    for job in jobs.values():
        assert job["upkeep"]["renew"] == job["prior"]
        for period in SIDES:
            r = job["results"][period]
            assert set(r) == {
                "clear",
                "existing",
                "acceptance",
                "onboarding",
                "handoffs",
                "all",
                "uniform",
            }
            for i, x in enumerate(r["uniform"]):
                difference(x, sum(r[f][i] for f in ("acceptance", "onboarding", "handoffs")) / 3)
    signals = {}
    for row in read("review-signal"):
        if row["domain"] == "all":
            key = row["stage"] + "_" + row["regime"]
            counts = {k: int(v) for k, v in row.items() if k not in ("stage", "domain", "regime")}
            assert counts["success_varies"] == panels[key]["variation"]["informative"]
            assert counts["n"] == 640
            signals[key] = counts
    assert len(signals) == 4
    held_out(read, info["learning"], jobs)
    return dict(
        prices=prices(read, panels),
        panels=panels,
        signals=signals,
        jobs=jobs,
        bandit=info["learning"],
        conditional=info["conditional"],
    )
