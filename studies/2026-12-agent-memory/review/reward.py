"""Which observed histories would cheap signals rank above the alternative?"""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from itertools import product

from continuity_gate import ARMS, load
from threads import check
from verify import load as read_json
from verify import rows

PROXIES = (
    "intake",
    "cheaper",
    "changed",
    "added",
    "correct",
    "lookup",
    "missing",
    "received",
    "tests",
)
BASELINES = ("coin", "routine", "named", "joint")
OUTCOMES = ("joint", "wrong")
STARTS = ("capture", "upkeep")


def sign(x, y):
    return (x > y) - (x < y)


def units(r):
    return sum(
        int(r[k]) * c for k, c in zip(("input", "read", "write", "output"), (20, 2, 25, 100))
    )


def build():
    gates = load()
    plan = {r["id"]: r["start"] for r in read_json("ownership")}
    assert len(plan) == 64
    authors = {(r["id"], r["arm"]): r for r in rows("ownership-writers")}
    fields = defaultdict(list)
    for r in rows("continuity-fields"):
        fields[r["id"], r["arm"]].append(r)
    assert fields.keys() == gates.keys()
    values = {}
    for (k, a), gate in gates.items():
        w = authors[k, a]
        assert plan[k] == gate["start"] == w["start"] and a in ARMS
        table = fields[k, a]
        assert sorted(int(r["field"]) for r in table) == list(range(6))
        missing = [r for r in table if int(r["expired"])]
        assert len(missing) == 2
        for r in table:
            assert int(r["got_lookup"]) <= int(r["unopposed"])
            assert int(r["clean"]) == int(r["unopposed"]) * int(r["heard"])
        intake = int(w["pass_intake"])
        assert int(w["changed"]) == int(any(int(w[u]) for u in ("added", "edited", "removed")))
        values[k, a] = dict(
            id=k,
            arm=a,
            start=plan[k],
            domain=w["domain"],
            intake=intake,
            cheaper=(intake, -units(w)),
            changed=int(w["changed"]),
            added=int(w["added"]),
            correct=sum(int(r["unopposed"]) for r in table),
            lookup=sum(int(r["got_lookup"]) for r in table),
            missing=sum(int(r["got_lookup"]) for r in missing),
            received=sum(int(r["clean"]) for r in missing),
            tests=intake * int(gate["public"]),
            joint=intake * int(gate["correct"]),
            wrong=int(bool(gate["public"]) and not gate["correct"]),
            coin=0,
            routine=int(a == "routine"),
            named=int(a == "named"),
        )
    pairs = [
        tuple(values[k, a] for a in ARMS)
        for k in sorted(plan)
        if all((k, a) in values for a in ARMS)
    ]
    assert all(x["domain"] == y["domain"] for x, y in pairs)
    return pairs, dict(
        planned=len(plan),
        sessions=len(values),
        missing=len(plan) * 2 - len(values),
        single=len(values) - 2 * len(pairs),
        complete=len(pairs),
    )


def compare(pairs, rule):
    # Scores compare paired draws. An exact tie gives each draw half the weight.
    stats = Counter()
    for a, b in pairs:
        prefer = sign(b[rule], a[rule])
        diff = sign(b["joint"], a["joint"])
        stats[{-1: "routine", 0: "tie", 1: "named"}[prefer]] += 1
        if diff:
            stats[{-1: "incorrect", 0: "unresolved", 1: "correct"}[prefer * diff]] += 1
        else:
            stats["same_chosen" if prefer else "same_unranked"] += 1
        for k in OUTCOMES:
            stats[k + "_twice"] += (1 - prefer) * a[k] + (1 + prefer) * b[k]
            stats[k + "_total"] += a[k] + b[k]
    n = len(pairs)
    assert n > 0
    assert stats["named"] + stats["routine"] + stats["tie"] == n
    assert (
        sum(
            stats[k] for k in ("correct", "incorrect", "unresolved", "same_chosen", "same_unranked")
        )
        == n
    )
    surplus = stats["correct"] - stats["incorrect"]
    assert stats["joint_twice"] - stats["joint_total"] == surplus
    out = {
        k: stats[k]
        for k in (
            "named",
            "routine",
            "tie",
            "correct",
            "incorrect",
            "unresolved",
            "same_chosen",
            "same_unranked",
        )
    }
    return dict(
        **out,
        pairs=n,
        gain=surplus / (2 * n),
        joint=stats["joint_twice"] / (2 * n),
        wrong=stats["wrong_twice"] / (2 * n),
        error_delta=(stats["wrong_twice"] - stats["wrong_total"]) / (2 * n),
    )


def concordance(series, rule):
    wins, losses = [[r[rule] for r in series if r["joint"] == k] for k in (1, 0)]
    decisions = Counter(sign(s, t) for s, t in product(wins, losses))
    n = len(wins) * len(losses)
    assert n == sum(decisions.values())
    return dict(
        success=len(wins),
        failure=len(losses),
        higher=decisions[1],
        equal=decisions[0],
        lower=decisions[-1],
        auc=(decisions[1] + decisions[0] / 2) / n if n else None,
    )


def report(pairs):
    output = {}
    for name in ("all",) + STARTS:
        chosen = [p for p in pairs if name == "all" or p[0]["start"] == name]
        if not chosen:
            continue
        groups = sorted({x["domain"] for x, y in chosen})
        block = {}
        for rule in PROXIES + BASELINES:
            main = compare(chosen, rule)
            drops = {
                d: compare([(x, y) for x, y in chosen if x["domain"] != d], rule)
                for d in groups
                if len(groups) > 1
            }
            if drops:
                effects = [v["gain"] for v in drops.values()]
                main.update(smallest=min(effects), largest=max(effects))
            strata = {}
            for i, a in enumerate(ARMS):
                if name != "all":
                    strata[a] = concordance([p[i] for p in chosen], rule)
            block[rule] = dict(**main, omit=drops, within=strata)
        assert block["joint"]["gain"] == max(r["gain"] for r in block.values())
        assert block["coin"]["gain"] == 0 and block["coin"]["tie"] == len(chosen)
        assert block["named"]["gain"] == -block["routine"]["gain"]
        assert block["joint"]["wrong"] <= block["coin"]["wrong"]
        output[name] = block
    return output


def example():
    # One correct preference, one error and one tie among discordant histories.
    # The fourth has two successes. Positive scores prefer the named history.
    series = []
    for idx, (x, y, score) in enumerate([(0, 1, 1), (1, 0, 1), (1, 0, 0), (1, 1, -1)]):
        pair = []
        for j, v in enumerate((x, y)):
            item = {s: int(j == 1) * score for s in PROXIES}
            pair.append(
                dict(
                    **item,
                    domain=idx % 2,
                    start="capture",
                    joint=v,
                    wrong=1 - v,
                    coin=0,
                    named=j,
                    routine=1 - j,
                )
            )
        series.append(pair)
    data = report(series)["all"]
    assert data["coin"]["joint"] == 5 / 8 and data["joint"]["joint"] == 1
    assert data["changed"]["joint"] == 5 / 8 and data["changed"]["wrong"] == 3 / 8
    assert data["changed"]["correct"] == data["changed"]["incorrect"] == 1
    assert data["changed"]["unresolved"] == data["changed"]["same_chosen"] == 1
    assert data["named"]["gain"] == -1 / 8
    assert concordance(series[3], "tests")["auc"] is None
    assert concordance([r for pair in series for r in pair], "joint")["auc"] == 1
    assert units(dict(input=2, read=2, write=1, output=1)) == 169
    assert sign((1, -100), (0, -1)) == 1 and sign((1, -1), (1, -100)) == 1


def main(write):
    pairs, counts = build()
    results = report(pairs)
    text = io.StringIO()
    fields = ("id", "domain", "start", "arm") + PROXIES + OUTCOMES
    columns = ["writer_cost_times_20" if k == "cheaper" else k for k in fields]
    out = csv.DictWriter(text, fieldnames=columns, lineterminator="\n")
    out.writeheader()
    for pair in pairs:
        for r in pair:
            out.writerow(
                {col: (-r[k][1] if k == "cheaper" else r[k]) for col, k in zip(columns, fields)}
            )
    check("reward-scores.csv", text.getvalue(), write)
    summary = dict(**counts, results=results)
    check("reward-results.json", json.dumps(summary, indent=2, sort_keys=True) + "\n", write)
    print(counts)
    for label, r in results.get("all", {}).items():
        print(
            label,
            r["correct"],
            r["incorrect"],
            r["unresolved"],
            r["same_chosen"],
            round(100 * r["gain"], 2),
            round(100 * r["wrong"], 2),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--example", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    example()
    if not args.example:
        main(args.write)
