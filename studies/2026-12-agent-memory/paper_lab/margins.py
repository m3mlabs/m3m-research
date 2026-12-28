"""Reader break-even analysis. Unobserved equal-store costs are never imputed."""

import argparse
from statistics import mean

from .effects import DEST, RATES, bundle, cost, data
from .native_results import FRAME, key
from .score import table
from .statistics import estimate

LABELS = {"contracts": ["A1", "A2", "B"], "handoff": ["H1", "H2"], "joined": ["S"], "inline": ["C"]}
LOSSES = (0, 50000, 200000)
PROPORTIONS = (0, 0.01, 0.05, 0.1, 0.25, 1)


def values(case, sessions):
    k = case["id"]
    pair = [sessions.get((k, case[a])) for a in ("treatment", "comparator")]
    if int(case["identical"]):
        assert pair == [None, None]
        return 0, {s: 0 for s in RATES}
    x, y = pair
    return (int(x["resolved"]) - int(y["resolved"]), {s: cost(y, s) - cost(x, s) for s in RATES})


def rollup(cases, sessions, label):
    scores = [values(c, sessions) for c in cases]
    for scenario in RATES:
        for loss in LOSSES:
            deltas = [spending[scenario] + loss * change for change, spending in scores]
            stats = estimate(deltas, bounded=False)
            yield dict(
                question=label,
                scenario=scenario,
                loss=loss,
                completion=mean(y for y, _ in scores),
                reader_saving=mean(s[scenario] for _, s in scores),
                **stats,
            )


def mix(rows):
    grid = {(r["question"], r["scenario"], r["loss"]): r["mean"] for r in rows}
    for scenario in RATES:
        for loss in LOSSES:
            full = grid["A1", scenario, loss]
            gap = grid["A2", scenario, loss]
            threshold = None if full == gap else full / (full - gap)
            for q in PROPORTIONS:
                yield dict(
                    scenario=scenario,
                    loss=loss,
                    fraction=q,
                    full=full,
                    expiry=gap,
                    mean=full * (1 - q) + gap * q,
                    crossing=threshold if threshold is not None and 0 <= threshold <= 1 else None,
                )


def upstream(sessions, writers):
    paths = {(w["id"], w["start"]): w for w in writers}
    ids = list(dict.fromkeys(k[0] for k in paths))
    assert len(paths) == 128 and len(ids) == 64
    for name in ("writer", "writer_and_carry"):
        for scenario in RATES:
            records = []
            for k in ids:
                operands = []
                for arm in ("upkeep", "capture"):
                    writer = paths[k, arm]
                    reader = sessions.get((k, arm + "_carry"))
                    value = cost(writer, scenario)
                    if name == "writer_and_carry":
                        if reader is None:
                            break
                        value += cost(reader, scenario)
                    operands.append(value)
                if len(operands) == 2:
                    records.append(operands)
            deltas = [x - y for x, y in records]
            if len(deltas) > 1:
                stats = estimate(deltas, bounded=False)
            else:
                stats = dict(n=len(records), mean=mean(deltas) if deltas else None)
            yield dict(
                work=name,
                scenario=scenario,
                upkeep=mean(x for x, y in records) if records else None,
                capture=mean(y for x, y in records) if records else None,
                **stats,
            )


def analyze(panel):
    prefix = "" if panel == "contracts" else panel + "-"
    sessions = {key(r): r for r in data(prefix + "sessions")}
    comparisons = bundle(data(panel + "-effects"), lambda r: r["question"])
    rows = []
    for label in LABELS[panel]:
        cases = comparisons[label]
        rows.extend(rollup(cases, sessions, label))
        if label == "B":
            for g, v in bundle(cases, lambda r: FRAME[r["id"]]["lapse"]).items():
                rows.extend(rollup(v, sessions, "B_expiry" if g else "B_full"))
    table(DEST / (panel + "-margins.csv"), rows)
    if panel == "contracts":
        table(DEST / "portfolio-mix.csv", mix(rows))
    if panel == "handoff":
        table(DEST / "upstream-cost.csv", upstream(sessions, data("handoff-writers")))
    print(panel, len(rows), "cost scenarios")


def check():
    base = dict(id="r", arm="a", input=1000, write=0, read=100, output=100, resolved="0")
    treatment = dict(base, arm="t", resolved="1", input=900, output=160)
    settings = {key(k): k for k in (base, treatment)}
    x = dict(id="r", treatment="t", comparator="a", identical=0)
    y = dict(x, id="absent", identical=1)
    rows = list(rollup([x, y], settings, "A1"))
    assert rows[0]["mean"] == -100 and rows[1]["mean"] == 24900
    assert rows[0]["completion"] == 0.5
    grid = list(mix(rows + [dict(r, question="A2", mean=-r["mean"]) for r in rows]))
    assert grid[0]["crossing"] == 0.5 and grid[0]["mean"] == -100 and grid[5]["mean"] == 100
    print("Reader margin calibration passed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", choices=list(LABELS) + ["check"])
    a = p.parse_args()
    if a.panel == "check":
        check()
    else:
        analyze(a.panel)
