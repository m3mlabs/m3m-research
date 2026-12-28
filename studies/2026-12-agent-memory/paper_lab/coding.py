"""Bind each content judgment to dated public evidence and separate the sampling strata."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from statistics import median

from scipy.stats import hypergeom

from .content import load_one
from .design import ROOT
from .score import lines, stable, table

SUBSTANTIVE = {"preserve", "revise"}
LABELS = SUBSTANTIVE | {"unrelated", "pointer", "uncertain", "empty"}
SUPPORT = {"request": "R", "discussion": "R", "code": "B", "history": "G", "uncertain": "L"}


def combine(tags, design, folder, filename="content.jsonl"):
    output = []
    citations = []
    for case, entry in zip(design, tags, strict=True):
        n, kind, where, anchors, statement = entry
        n = int(n)
        assert n == case["number"] and kind in LABELS
        assert not (("empty" == kind) ^ (case["earlier"] is None))
        assert where in SUPPORT if kind in SUBSTANTIVE else where == "-"
        assert 35 < len(statement) < 380 and statement.endswith(".")
        points = anchors.split()
        assert len(set(points)) == len(points)
        groups = {point[0] for point in points}
        if kind != "empty":
            assert groups.issuperset({"R", "L", "G"}) or (
                kind == "unrelated" and {"L", "G"} <= groups
            )
        if kind in SUBSTANTIVE:
            assert SUPPORT[where] in groups
        if folder:
            data = load_one(folder, n, filename)
            for k in points:
                assert re.fullmatch(r"[ERGLB][1-9][0-9]*", k)
                body = data["documents"][k[0]]
                j = int(k[1:]) - 1
                if j >= len(body) or not body[j].strip():
                    raise ValueError((n, k))
                citations.append(
                    dict(number=n, ref=k, sha256=hashlib.sha256(body[j].encode()).hexdigest())
                )
        output.append(
            dict(**case, assessment=kind, support=where, evidence=anchors, interpretation=statement)
        )
    if filename == "content.jsonl":
        assert len(output) == 127 and len({x["id"] for x in output}) == 127
    else:
        assert len(output) == len({(x["id"], x["earlier"]) for x in output})
    return output, citations


def bounds(selected, audited=100, population=925, alpha=0.05):
    """Equal-tail confidence set by inverting finite-population sampling without replacement."""
    successes = list(range(selected, population - audited + selected + 1))
    lower = hypergeom.sf(selected - 1, population, successes, audited)
    upper = hypergeom.cdf(selected, population, successes, audited)
    inside = [y for i, y in enumerate(successes) if min(lower[i], upper[i]) >= alpha / 2]
    return [min(inside), max(inside)]


def describe(rows):
    meaningful = [r for r in rows if r["assessment"] in SUBSTANTIVE]
    return dict(
        n=len(rows),
        projects=len({r["project"] for r in rows}),
        counts=Counter(r["assessment"] for r in rows),
        support=Counter(r["support"] for r in meaningful),
        substantive=len(meaningful),
        directly_ranked=sum(r["rank"] <= 5 for r in meaningful),
        age_days=median(r["age_days"] for r in meaningful) if meaningful else None,
        older_in_schedule=sum(r["scheduled"] for r in meaningful),
        nominated=sum(bool(r["earlier"]) for r in rows),
        outcome_sources=Counter(r["source"] for r in meaningful),
    )


def summarize(rows):
    result = {}
    for key, groups in (
        ("stratum", ("lead", "audit")),
        (
            "source",
            (
                "lexical",
                "issue_reference",
                "before_reference",
                "later_only",
                "callable",
                "line",
                "empty",
            ),
        ),
    ):
        result[key] = {name: describe([r for r in rows if r[key] == name]) for name in groups}
    audit = result["stratum"]["audit"]
    lead = result["stratum"]["lead"]
    assert (lead["n"], audit["n"]) == (27, 100)
    measures = {
        "preserve": lambda r: r["assessment"] == "preserve",
        "revise": lambda r: r["assessment"] == "revise",
        "substantive": lambda r: r["assessment"] in SUBSTANTIVE,
        "all_uncertain_positive": lambda r: r["assessment"] in SUBSTANTIVE | {"uncertain"},
        "history": lambda r: r["support"] == "history",
        "code": lambda r: r["support"] == "code",
        "request_or_discussion": lambda r: r["support"] in ("request", "discussion"),
        "with_scheduled_earlier": lambda r: r["assessment"] in SUBSTANTIVE and bool(r["scheduled"]),
    }
    for key, f in measures.items():
        a = sum(f(r) for r in rows if r["stratum"] == "audit")
        b = sum(f(r) for r in rows if r["stratum"] == "lead")
        result.setdefault("weighted", {})[key] = dict(
            audit=a,
            lead=b,
            fraction=(a * 9.25 + b) / 952,
            interval=[(v + b) / 952 for v in bounds(a)],
        )
    result["all"] = describe(rows)
    return result


def main(folder, destination):
    design = [json.loads(v) for v in (destination / "content.jsonl").read_text().splitlines()]
    coded = []
    for path in sorted((destination / "labels").glob("*.tsv")):
        with path.open() as f:
            coded.extend(csv.reader(f, delimiter="\t"))
    rows, spans = combine(coded, design, folder)
    stats = summarize(rows)
    labels = [{**r, "callable": "|".join(r["callable"])} for r in rows]
    table(destination / "content-review.csv", labels)
    if folder:
        lines(destination / "content-evidence.jsonl", spans)
        print(len(spans), "cited lines verified")
    stable(
        destination / "content-summary.json",
        json.dumps(stats, sort_keys=True, indent=2, allow_nan=False) + "\n",
    )
    print(stats["stratum"])
    print(stats["weighted"]["substantive"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--dossiers", type=Path)
    p.add_argument("--dest", type=Path, default=ROOT / "paper")
    args = p.parse_args()
    main(args.dossiers, args.dest)
