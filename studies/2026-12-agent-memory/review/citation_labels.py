"""Trace the masked message judgments back to the pinned first-parent calendar."""

import argparse
import json
import re
from collections import Counter
from statistics import median

if __package__:
    from .citation_frame import PAPER, build, sha
else:
    from citation_frame import PAPER, build, sha

LETTERS = "BFCKPAXU"
DECISIONS = frozenset("FCK")


def load_sheets(phase, count):
    grades = {}
    for f in sorted((PAPER / "returns").glob(phase + "-*.tsv")):
        assert f.stem == f"{phase}-{len(grades) + 1:04d}"
        text = f.read_text(encoding="utf-8").splitlines()
        assert text
        for line in text:
            n, grade, why = line.split("\t")
            assert int(n) == len(grades) + 1 and n == str(int(n))
            assert re.fullmatch("[" + LETTERS + "][01][01]", grade)
            assert len(why) >= 26 and why.endswith(".") and why[0].isupper()
            assert grade[0] != "X" or grade[2] == "0"
            grades[int(n)] = (grade, why)
    assert len(grades) == count
    return grades


def labelled(sample, group="initial", second_group="again"):
    initial = load_sheets(group, len(sample))
    repeat = load_sheets(second_group, (len(sample) + 9) // 10)
    again = sorted(sample, key=lambda t: sha("again|" + t["project"] + "|" + t["later"]))[
        : len(repeat)
    ]
    back = {r["index"]: n for n, r in enumerate(again, 1)}
    assert len(initial) == len(sample) and len(back) == len(repeat)
    rated = []
    for r in sample:
        n = r["index"]
        grade, reason = initial[n]
        other, why = repeat.get(back.get(n), ("", ""))
        rated.append(
            dict(
                **r,
                grade=grade,
                category=grade[0],
                decision=int(grade[0] in DECISIONS),
                reason=int(grade[1]),
                consequence=int(grade[2]),
                explanation=reason,
                retest=back.get(n, ""),
                second=other,
                explanation2=why,
            )
        )
    return rated


def concordance(rated, project):
    pairs = [(str(project(r["grade"])), str(project(r["second"]))) for r in rated if r["retest"]]
    assert len(pairs) == (len(rated) + 9) // 10
    a, b = map(Counter, zip(*pairs))
    n = len(pairs)
    hits = sum(x == y for x, y in pairs)
    expected = sum(a[k] * b[k] for k in a)
    return dict(
        n=n,
        agreed=hits,
        mismatches=[
            r["index"] for r in rated if r["retest"] and project(r["grade"]) != project(r["second"])
        ],
        confusion=dict(sorted(Counter(f"{x}-{y}" for x, y in pairs).items())),
        kappa=round((n * hits - expected) / (n * n - expected), 4) if expected < n * n else None,
    )


def counts(entries):
    def sites(rows):
        return len({r["project"] for r in rows})

    def profile(rows):
        return dict(
            n=len(rows),
            projects=sites(rows),
            sources=len({r["earlier"] for r in rows}),
            reason=sum(r["reason"] for r in rows),
            consequence=sum(r["consequence"] for r in rows),
            both=sum(r["reason"] * r["consequence"] for r in rows),
        )

    choices = [r for r in entries if r["decision"]]
    return dict(
        sample=profile(entries),
        engineering=profile(choices),
        reversal=profile([r for r in entries if r["category"] == "B"]),
        codes={k: sum(r["category"] == k for r in entries) for k in LETTERS},
    )


def period(r):
    return (
        "7-29"
        if r["lag"] < 30 * 86400
        else "30-179"
        if r["lag"] < 180 * 86400
        else "180-364"
        if r["lag"] < 365 * 86400
        else "365+"
    )


def steps(r):
    return (
        "0-9"
        if r["intervening"] < 10
        else "10-99"
        if r["intervening"] < 100
        else "100-999"
        if r["intervening"] < 1000
        else "1000+"
    )


def form(r):
    if r["shortest"]:
        return "full" if r["full"] else "short"
    return "link" if {"link", "qualified"}.intersection(r["styles"].split()) else "number"


def describe(rows):
    reasons = [r for r in rows if r["decision"]]
    earlier = {}
    for r in reasons:
        earlier.setdefault(r["earlier"], []).append(r)
    links = {r["later"]: r["index"] for r in reasons}
    chains = [(links[r["earlier"]], r["index"]) for r in reasons if r["earlier"] in links]
    inconsistent = sum(len(set(r["reason"] for r in group)) > 1 for group in earlier.values())
    return dict(
        links=chains,
        repeated_sources=sum(len(g) > 1 for g in earlier.values()),
        inconsistent_reason=inconsistent,
        peak_uses=max(map(len, earlier.values())),
        median_lag_days=round(median(r["lag"] for r in reasons) / 86400, 1),
        median_intervening=median(r["intervening"] for r in reasons),
        max_intervening=max(r["intervening"] for r in reasons),
        lag_over_year=sum(r["lag"] >= 365 * 86400 for r in reasons),
        over_hundred=sum(r["intervening"] >= 100 for r in reasons),
    )


def summarize(rated):
    def group(key):
        return {k: counts([r for r in rated if key(r) == k]) for k in sorted(set(map(key, rated)))}

    projects = sorted({r["project"] for r in rated})

    def omit(keys):
        return counts([r for r in rated if r["project"] not in keys])

    return dict(
        all=counts(rated),
        reuse=describe(rated),
        by_category=group(lambda r: r["category"]),
        by_form=group(form),
        by_days=group(period),
        by_intervening=group(steps),
        by_project=group(lambda r: r["project"]),
        without={p: omit([p]) for p in projects},
        without_two=omit(["django/django", "aio-libs/aiohttp"]),
        repeat=dict(
            whole=concordance(rated, lambda x: x),
            category=concordance(rated, lambda x: x[0]),
            engineering=concordance(rated, lambda x: int(x[0] in DECISIONS)),
            reason=concordance(rated, lambda x: x[1]),
            consequence=concordance(rated, lambda x: x[2]),
        ),
    )


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    ratings = labelled(build()[2])
    assert len(ratings) == 768
    result = summarize(ratings)
    emit_table("citation-readings", ratings, args.write)
    check("citation-labels.json", json.dumps(result, sort_keys=True, indent=2) + "\n", args.write)
    print(result["all"], result["reuse"])
    print({k: v["agreed"] for k, v in result["repeat"].items()})
