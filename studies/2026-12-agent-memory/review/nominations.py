"""Recompute D and count distinct decisions noticed through either assessment procedure."""

import argparse
import json
from collections import Counter, defaultdict
from functools import lru_cache
from math import comb

from age import P, R, csv_text, emit, encode, read, timeline

DECISIONS = {"preserve", "revise"}


@lru_cache(None)
def limits(x, size=925, sample=100):
    """Equal tails at 1/40. Use integer hypergeometric weights, including the observation."""
    denom = comb(size, sample)

    def first_possible(observed):
        lo, hi = 0, size
        while lo < hi:
            mid = (lo + hi) // 2
            mass = sum(
                comb(mid, k) * comb(size - mid, sample - k) for k in range(observed, sample + 1)
            )
            if mass * 40 >= denom:
                hi = mid
            else:
                lo = mid + 1
        return lo

    return [first_possible(x), size - first_possible(sample - x)]


def mix(audit, lead):
    return dict(
        audit=audit,
        lead=lead,
        fraction=(audit * 9.25 + lead) / 952,
        interval=[(s + lead) / 952 for s in limits(audit)],
    )


def survey():
    tasks = [r for r in read(R / "replay.csv") if r["in_queue"] == r["reviewable"] == "1"]
    leads = {r["reader"] for r in read(R / "replay-cross-file.csv")}
    tasks.sort(key=lambda r: int(r["screen_rank"]))
    ordinary = [r["id"] for r in tasks if r["id"] not in leads]
    assert (len(tasks), len(leads), len(ordinary)) == (952, 27, 925)
    reported = read(R / "replay-review-sample.csv")
    one = {r["id"]: r for r in read(P / "content-review.csv")}
    selected = leads | set(ordinary[:100])
    expected = [x["id"] for x in tasks if x["id"] in selected]
    assert expected == [s["reader"] for s in reported] and selected == set(one)
    for x in reported:
        k = x["reader"]
        assert x["stratum"] == one[k]["stratum"] == ("lead" if k in leads else "audit")
        assert (int(x["sampled"]), int(x["eligible"])) == ((27, 27) if k in leads else (100, 925))
    summary = json.loads((P / "content-summary.json").read_text(encoding="utf-8"))
    checks = {
        "preserve": lambda r: r["assessment"] == "preserve",
        "revise": lambda r: r["assessment"] == "revise",
        "substantive": lambda r: r["assessment"] in DECISIONS,
        "all_uncertain_positive": lambda r: r["assessment"] in DECISIONS | {"uncertain"},
        "history": lambda r: r["support"] == "history",
        "code": lambda r: r["support"] == "code",
        "request_or_discussion": lambda r: r["support"] in ("request", "discussion"),
        "with_scheduled_earlier": lambda r: (
            r["assessment"] in DECISIONS and r["scheduled"] == "True"
        ),
    }
    for name, rule in checks.items():
        counts = Counter(r["stratum"] for r in one.values() if rule(r))
        assert summary["weighted"][name] == mix(counts["audit"], counts["lead"])
    return tasks, leads, one


def overlap(tasks, leads, one):
    prior = timeline()
    pairs = [r for r in read(P / "inspection-pairs.csv") if r["calendar"] == "1"]
    assert len(pairs) == 1924
    assert {(r["id"], r["earlier"]) for r in pairs} == {
        key for key, x in prior.items() if x["reviewed"]
    }
    spread = defaultdict(dict)
    for r in pairs:
        k, e = r["id"], r["earlier"]
        assert prior[k, e]["decision"] == r["assessment"]
        if k in one and one[k]["earlier"] == e:
            for key in ("assessment", "support", "evidence"):
                assert one[k][key] == r[key], (k, e, key)
        spread[k][e] = r
    out = []
    for x in tasks:
        k = x["id"]
        d = one.get(k, {})
        e = d.get("earlier", "")
        m = spread[k]
        found = sorted(i for i, r in m.items() if r["assessment"] in DECISIONS)
        some = int(d.get("assessment") in DECISIONS)
        both = int(some and bool(found))
        s = "none"
        if both:
            s = "same" if e in found else "different"
        elif some:
            s = "single"
        elif found:
            s = "calendar"
        assert not (e in found and not some)
        out.append(
            dict(
                id=k,
                project=x["project"],
                stratum=d.get("stratum", "not_sampled"),
                single_label=d.get("assessment", ""),
                single_support=d.get("support", ""),
                earlier=e,
                in_schedule=int((k, e) in prior) if e else "",
                considered=int(e in m) if e else "",
                pool=len(m),
                calendar=len(found),
                decisions="|".join(found),
                uncertain=sum(r["assessment"] == "uncertain" for r in m.values()),
                comparison=s if d else "not_sampled",
                observed=int(bool(found or some)),
            )
        )
    assert {x["id"] for x in out} == {
        x["id"]
        for x in read(R / "replay-stream.jsonl")
        if x["tree"] == "checked" and x["role"] == "reader"
    }
    summary = {}
    for label in ("audit", "lead", "pooled", "frame"):
        q = [
            v
            for v in out
            if label == "frame"
            or v["stratum"] == label
            or (label == "pooled" and v["stratum"] != "not_sampled")
        ]
        summary[label] = dict(
            jobs=len(q),
            projects=len({x["project"] for x in q}),
            covered=sum(bool(x["pool"]) for x in q),
            pairs=sum(x["pool"] for x in q),
            decisions=sum(x["calendar"] for x in q),
            jobs_with_decision=sum(bool(x["calendar"]) for x in q),
            found=sum(x["observed"] for x in q),
            possible=sum(bool(x["observed"] or x["uncertain"]) for x in q),
            any_projects=len({x["project"] for x in q if x["observed"]}),
            cells=dict(Counter(x["comparison"] for x in q)),
            unmatched=Counter(
                ("eligible" if x["in_schedule"] else "outside")
                for x in q
                if x["comparison"] == "single"
            ),
        )
    summary["support"] = dict(Counter(r["support"] for r in pairs if r["assessment"] in DECISIONS))
    unique = {
        (r["id"], r["earlier"]): r
        for r in pairs + list(one.values())
        if r["assessment"] in DECISIONS
    }
    summary["combined_pairs"] = len(unique)
    summary["combined_support"] = dict(Counter(r["support"] for r in unique.values()))
    summary["combined_labels"] = dict(Counter(r["assessment"] for r in unique.values()))
    summary["reporting_sensitivity"] = {str(n): mix(n, 0) for n in [0, 1, 2, 5, 10]}
    return out, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    assert limits(0) == [0, 31] and limits(100) == [894, 925]
    values, stats = overlap(*survey())
    emit(P / "nomination-jobs.csv", csv_text(values), args.write)
    emit(P / "nomination-counts.json", encode(stats), args.write)
    for k in ("pooled", "frame"):
        print(k, stats[k])
