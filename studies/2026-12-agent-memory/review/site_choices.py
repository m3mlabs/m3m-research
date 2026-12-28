"""Recover the positional choices and the within-project opportunity predictions."""

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from statistics import median

if __package__:
    from .age import timeline
    from .portfolios import P, R, emit, encode, read
    from .prediction import csv_text, digest, plan
else:
    from age import timeline
    from portfolios import P, R, emit, encode, read
    from prediction import csv_text, digest, plan

PREDICTORS = ("margin", "sites", "events", "length", "prior")
LOCATIONS = ("first", "display", "widest", "plain", "site", "plain_mean", "site_mean")
STEPS = (1, 5, 10)


def verify_inputs(authors):
    expected = {(k, j): v for k, v in authors.items() for j in range(len(v["menu"]))}
    inputs = read(P / "site-inputs.jsonl")
    assert len(inputs) == len(expected) == len({r["digest"] for r in inputs}) == 3248
    assert sum(v["masked"] and not v["shift"] for v in inputs) == 5
    for r, (k, j) in zip(inputs, expected):
        v = expected[k, j]
        assert (r["id"], r["shift"], r["size"]) == (k, j, len(v["menu"]))
        assert r["base"] == v["input"] and 0 < r["tokens"] <= 6141
        assert re.fullmatch("[a-f0-9]{64}", r["digest"])
        assert (r["digest"] == r["base"]) == (not j and not r["masked"])
        if not j and not r["masked"]:
            assert r["tokens"] == v["tokens"]
    return inputs


def conditional(x, n):
    logits, probs = x["logits"], x["p"]
    assert len(logits) == len(probs) == n and all(math.isfinite(z) for z in logits)
    mass = math.fsum(probs)
    assert 0 < mass <= 1.00001 and min(probs) >= 0
    terms = [math.exp(z - max(logits)) for z in logits]
    values = [z / math.fsum(terms) for z in terms]
    assert all(abs(v - p / mass) < 1e-5 for p, v in zip(probs, values))
    return values


def score_checks(authors):
    inputs = verify_inputs(authors)
    trial = read(P / "site-scores.jsonl")
    setup = json.loads((P / "site-calibration.json").read_text())
    assert setup["weights"] == json.loads((P.parent / "checkpoint.json").read_text())["sha"]
    assert setup["same"] and setup["symbols"] == {
        "first": [63878, 88634],
        "digits": list(range(16, 24)),
        "suffix": {"plain": [63878, 220], "site": [63878, 12541, 220]},
    }
    assert len(trial) == len(inputs)
    checks = set(
        sorted(
            [k for k, v in authors.items() if v["menu"]],
            key=lambda k: digest("verify-placement", k),
        )[:24]
    )
    groups = defaultdict(list)
    for x, r in zip(inputs, trial):
        assert all(r[k] == v for k, v in x.items())
        assert bool(r["repeat"]) == (x["id"] in checks and x["shift"] == 0)
        if r["repeat"]:
            assert r["repeat"] == {k: r[k] for k in ("start", "plain", "site")}
        for key in ("start", "plain", "site"):
            conditional(r[key], 2 if key == "start" else x["size"])
        groups[x["id"]].append(r)
    assert len(groups) == 867
    return groups


def estimate(group, key):
    """Index by original display number even on rotations."""
    n = len(group)
    selections = []
    probs = [[] for _ in range(n)]
    for shift, row in enumerate(group):
        x = row[key]
        assert row["shift"] == shift
        for display, value in enumerate(conditional(x, n)):
            probs[(display + shift) % n].append(value)
        selections.append((shift + x["logits"].index(max(x["logits"]))) % n)
    avg = [math.fsum(values) / n for values in probs]
    assert abs(math.fsum(avg) - 1) < 1e-6
    return dict(winner=selections[0], balanced=avg.index(max(avg)), pivots=selections)


def interval(path):
    left, right = [int(v) for v in path.rsplit(":", 1)[1].split("-")]
    assert right >= left > 0
    return right - left + 1


def recover(authors, groups):
    entries = {r["id"]: r for r in read(R / "replay-stream.jsonl") if r["role"] == "reader"}
    files = {v["slot"]: {s.rsplit(":", 1)[0] for s in v["spans"]} for v in authors.values()}
    observations = {}
    for k in sorted(groups):
        r = authors[k]
        g = groups[k]
        before = entries[k]["prior"]
        assert len(g) == len(r["menu"]) and r["slot"] not in before
        ll = g[0]["start"]["logits"]
        row = dict(
            id=k,
            project=r["project"],
            sites=len(g),
            first=0,
            display=r["menu"][0],
            widest=max(range(len(g)), key=lambda j: interval(r["spans"][j])),
            events=r["events"],
            length=r["tokens"],
            prior=sum(bool(files[r["slot"]] & files[t]) for t in before),
            margin=ll[0] - ll[1],
            p_save=g[0]["start"]["p"][0],
            p_skip=g[0]["start"]["p"][1],
            mass=math.fsum(g[0]["start"]["p"]),
        )
        for key in ("plain", "site"):
            p = estimate(g, key)
            row[key] = r["menu"][p["winner"]]
            row[key + "_mean"] = r["menu"][p["balanced"]]
            row[key + "_mass"] = math.fsum(g[0][key]["p"])
            row[key + "_first"] = int(p["winner"] == 0)
            row[key + "_last"] = int(p["winner"] == len(g) - 1)
            row[key + "_same"] = int(len(set(p["pivots"])) == 1)
            row[key + "_once"] = int(p["winner"] == p["pivots"][1 % len(g)])
            row[key + "_tie"] = int(g[0][key]["logits"].count(max(g[0][key]["logits"])) > 1)
        observations[k] = row
    return observations


def attach(reviewed, observations):
    visits = defaultdict(list)
    for r in reviewed.values():
        visits[r["earlier"]].append(r)
    for k, x in observations.items():
        v = sorted(visits[k], key=lambda r: (r["opened"], r["id"]))
        assert v and all(x["project"] == r["project"] for r in v)
        x["visits"] = len(v)
        for n in STEPS:
            block = v[:n]
            x[f"reviewed{n}"] = int(any(r["reviewed"] for r in block)) if len(v) >= n else ""
            for kind in ("preserve", "revise"):
                x[f"{kind}{n}"] = (
                    int(any(r["decision"] == kind for r in block)) if len(v) >= n else ""
                )


def relative(positive, other, key):
    ties = wins = 0
    for x in positive:
        for y in other:
            wins += int(x[key] > y[key])
            ties += int(x[key] == y[key])
    return wins, ties


def concordance(frame, n, target, seen):
    per = defaultdict(list)
    for row in frame:
        if row["visits"] >= n and (not seen or row[f"reviewed{n}"]):
            per[row["project"]].append(row)
    for project, pool in sorted(per.items()):
        a = [r for r in pool if r[f"{target}{n}"]]
        b = [r for r in pool if not r[f"{target}{n}"]]
        total = len(a) * len(b)
        for key in PREDICTORS:
            wins, ties = relative(a, b, key)
            yield dict(
                n=n,
                target=target,
                reviewed=seen,
                predictor=key,
                project=project,
                releases=len(pool),
                positive=len(a),
                pairs=total,
                wins=wins,
                ties=ties,
                losses=total - wins - ties,
            )


def auc(rows):
    rate = defaultdict(list)
    for r in rows:
        rate[r["predictor"]].append(r)
    combined = {}
    for k, group in rate.items():
        pairs = sum(r["pairs"] for r in group)

        def credit(r):
            return r["wins"] + r["ties"] / 2

        usable = [r for r in group if r["pairs"]]
        combined[k] = dict(
            n=sum(r["releases"] for r in group),
            positive=sum(r["positive"] for r in group),
            projects=len(usable),
            pairs=pairs,
            micro=round(sum(map(credit, group)) / pairs, 8) if pairs else None,
            macro=round(math.fsum(credit(r) / r["pairs"] for r in usable) / len(usable), 8)
            if usable
            else None,
        )
    return combined


def controls(pool):
    out = {"menus": len(pool)}
    for k in ("mass", "plain_mass", "site_mass"):
        out[k] = dict(
            median=median(r[k] for r in pool), below_one_percent=sum(r[k] < 0.01 for r in pool)
        )
    out["save_higher"] = sum(r["margin"] > 0 for r in pool)
    out["tied_start"] = sum(r["margin"] == 0 for r in pool)
    out["both_words"] = sum(r["plain"] == r["site"] for r in pool)
    out["same_average"] = sum(r["plain"] == r["plain_mean"] for r in pool)
    for k in ("plain", "site"):
        for outcome in ("first", "last", "same", "once", "tie"):
            column = k + "_" + outcome
            out[column] = sum(r[column] for r in pool)
    return out


def analyze(write):
    authors = plan()[0]
    g = score_checks(authors)
    scores = recover(authors, g)
    attach(timeline(), scores)
    items = list(scores.values())
    assert len(items) == 867 and sum(v["visits"] >= 5 for v in items) == 697
    assert sum(v["sites"] > 1 for v in items) == 609
    # Both counts were nine. This retrospective identity check leaves the
    # previously reported scores, denominators and outcome definitions fixed.
    generated = {r["id"]: r for r in read(P / "forecast-writers.csv")}
    positive = {k for k, r in scores.items() if r["margin"] > 0}
    accepted = {k for k in scores if generated[k]["status"] == "save"}
    assert len(positive) == len(accepted) == 9
    assert all(g[k][0]["base"] == generated[k]["input_hash"] for k in scores)
    assert all(not g[k][0]["masked"] for k in positive | accepted)
    assert Counter(generated[k]["status"] for k in positive) == {"skip": 3, "save": 3, "format": 3}
    print("Generated saves also favoring SAVE over SKIP", len(accepted & positive))
    result = dict(
        all=controls(items),
        multiple=controls([r for r in items if r["sites"] > 1]),
        by_size={str(s): controls([r for r in items if r["sites"] == s]) for s in range(1, 9)},
    )
    report = []
    for n in STEPS:
        for target in ("preserve", "revise", "reviewed"):
            for subset in range(1 if target == "reviewed" else 2):
                current = list(concordance(items, n, target, subset))
                combo = auc(current)
                assert set(combo) == set(PREDICTORS)
                report.extend(current)
                result[f"{n}-{target}-{subset}"] = combo
    emit(P / "site-choices.csv", csv_text(items), write)
    emit(P / "site-projects.csv", csv_text(report), write)
    emit(P / "site-opportunity.json", encode(result), write)
    print("Multiple options", result["multiple"])
    for k in ("5-preserve-0", "5-reviewed-0", "5-preserve-1"):
        print(k, result[k]["margin"])
    return scores


def self_test():
    def pack(z):
        return dict(logits=z, p=[math.exp(x) * 0.01 for x in z])

    trial = [dict(shift=i, plain=pack(z)) for i, z in enumerate(([0, 1, 1], [3, 0, 1], [1, 0, 2]))]
    assert estimate(trial, "plain") == dict(winner=1, balanced=1, pivots=[1, 1, 1])
    alternate = [dict(shift=i, site=pack([1, 0, 0])) for i in range(3)]
    assert estimate(alternate, "site") == dict(winner=0, balanced=0, pivots=[0, 1, 2])
    inputs = plan()[0]
    verify_inputs(inputs)
    fake = {
        k: [
            dict(
                shift=i,
                plain=pack([0] * len(v["menu"])),
                site=pack([1] * len(v["menu"])),
                start=pack([0, 0]),
            )
            for i in range(len(v["menu"]))
        ]
        for k, v in inputs.items()
        if v["menu"]
    }
    f = recover(inputs, fake)
    attach(timeline(), f)
    assert all(v["margin"] == 0 and v["plain"] == v["display"] for v in f.values())
    demo = [
        dict(project="x", visits=1, preserve1=i, **{k: q for k in PREDICTORS})
        for i, q in [(1, 1), (0, 0), (0, 1), (0, 2)]
    ]
    assert auc(concordance(demo, 1, "preserve", 0))["margin"]["micro"] == 0.5


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--test", action="store_true")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    if args.test:
        self_test()
    else:
        analyze(args.write)
