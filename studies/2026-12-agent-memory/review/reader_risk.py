"""Descriptive consequences across two sets of previously scored direct displays.

This is post hoc. All 95% limits describe paired task variation using a t
reference. Constant differences are reported without a standard error.
No human review cost is present. Never sum cross-model token counts.
"""

import argparse
import json
from collections import Counter, defaultdict
from statistics import fmean

from continuity_gate import interval
from ratification import rounded
from threads import check
from verify import load, rows

LABELS = {"status": ("proposed", "confirmed"), "original": ("source", "confirmed")}
DATES = {
    "september": ("sep_proposed", "sep_confirmed"),
    "november": ("nov_proposed", "nov_confirmed"),
    "update": ("nov_confirmed", "repair"),
    "delete": ("nov_confirmed", "remove"),
    "both": ("remove", "repair"),
}
CATEGORIES = ("hold", "format", "capped", "failed", "error", "correct")


def classify(row):
    if int(row["resolved"]):
        assert row["wrong"] == "0"
        return "correct"
    if int(row["wrong"]):
        return "error"
    if row["status"] == "program":
        return "failed"
    assert row["status"] in CATEGORIES[:3]
    return row["status"]


def summarise(row):
    totals = {k: int(row[k]) for k in ("input", "read", "write", "output")}
    yes, no = int(row["resolved"]), int(row["wrong"])
    assert yes + no == int(row["form"])
    return dict(
        **totals,
        calls=1,
        solved=yes,
        wrong=no,
        hold=int(row["status"] == "hold"),
        other=int(row["form"] == "0" and row["status"] != "hold"),
        net1=yes - no,
        net5=yes - 5 * no,
    )


def comparison(pairs, a, b):
    groups = defaultdict(list)
    counts = Counter()
    changes = defaultdict(list)
    by_category = defaultdict(list)
    for job in pairs:
        x, y = job[a], job[b]
        assert x["id"] == y["id"] and x["domain"] == y["domain"]
        lx, ly = classify(x), classify(y)
        counts[lx + "/" + ly] += 1
        left, right = summarise(x), summarise(y)
        for k in left:
            if k != "calls":
                changes[k].append(right[k] - left[k])
        groups[x["domain"]].append(len(changes["solved"]) - 1)
        by_category[lx].append(ly)
    n = len(pairs)
    assert sum(counts.values()) == n
    assert all(
        z == x - 5 * y for x, y, z in zip(changes["solved"], changes["wrong"], changes["net5"])
    )
    assert all(
        x + y + z + t == 0
        for x, y, z, t in zip(
            changes["solved"], changes["wrong"], changes["hold"], changes["other"]
        )
    )
    assert set(map(len, groups.values())) == {n // 8} and len(groups) == 8
    stats = {}
    for k, v in changes.items():
        means = {name: fmean(v[i] for i in ids) for name, ids in groups.items()}
        stats[k] = dict(
            **interval(v),
            total=sum(v),
            domains=means,
            drop_min=min(
                (sum(v) - len(groups[m]) * val) / (n - len(groups[m])) for m, val in means.items()
            ),
            drop_max=max(
                (sum(v) - len(groups[m]) * val) / (n - len(groups[m])) for m, val in means.items()
            ),
        )
    return dict(
        left=a,
        right=b,
        n=n,
        transitions=counts,
        baseline=Counter({k: len(values) for k, values in by_category.items()}),
        changes=stats,
    )


def analyze(panel):
    dated = panel == "supersession"
    kind = DATES if dated else LABELS
    source = load(panel + "-results")
    ix = defaultdict(dict)
    for row in rows(panel + "-sessions"):
        key = row["id"]
        assert row["arm"] not in ix[key]
        ix[key][row["arm"]] = row
    assert source["calls"] == sum(map(len, ix.values())) == (3072 if dated else 768)
    offers = (source["summaries"]["all"] if dated else source)["arms"]
    assert len(ix) == (512 if dated else 192)
    assert all(set(job) == set(offers) for job in ix.values())
    all_values = {}
    for arm in offers:
        units = [summarise(d[arm]) for d in ix.values()]
        summary = {k: sum(v[k] for v in units) for k in units[0]}
        actual = offers[arm]
        assert all(summary[k] == actual[k] for k in ("input", "output", "wrong"))
        assert summary["solved"] == actual["resolved"]
        assert sum(summary[k] for k in ("solved", "wrong", "hold", "other")) == len(ix)
        all_values[arm] = summary
    contrasts = {k: comparison(list(ix.values()), *s) for k, s in kind.items()}
    if dated:
        for name, check_id in [("update", "fix"), ("delete", "drop"), ("both", "keep")]:
            orig = source["summaries"]["all"]["changes"][check_id]["estimate"]
            assert abs(contrasts[name]["changes"]["solved"]["mean"] - orig["mean"]) < 1e-10
    else:
        orig = source["contrasts"]["confirmed"]["resolved"]["estimate"]
        assert abs(contrasts["status"]["changes"]["solved"]["mean"] - orig["mean"]) < 1e-10
    return dict(arms=all_values, contrasts=contrasts)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    data = rounded({k: analyze(k) for k in ("ratify-opus", "ratify-qwen", "supersession")})
    check(
        "reader-risk.json", json.dumps(data, indent=2, sort_keys=True) + "\n", p.parse_args().write
    )
    for label, d in data.items():
        for name, z in d["contrasts"].items():
            print(
                label,
                name,
                *[
                    z["changes"][key]["total"]
                    for key in ("solved", "wrong", "hold", "net1", "net5")
                ],
            )
