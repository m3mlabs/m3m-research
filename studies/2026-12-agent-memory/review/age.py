"""Screen the frozen, previously reviewed pairs by dates and intervening releases."""

import argparse
from collections import defaultdict
from datetime import datetime
from statistics import median

if __package__:
    from .portfolios import P, R, emit, encode, read
    from .prediction import csv_text, plan
else:
    from portfolios import P, R, emit, encode, read
    from prediction import csv_text, plan

DAYS = [30, 90, 365]
NEWER = [1, 5, 10]


def timeline():
    authors, reviews, decisions, _ = plan()
    book = [r for r in read(R / "replay-stream.jsonl") if r["tree"] == "checked"]
    writers = {r["slot"]: r for r in book if r["role"] == "writer"}
    jobs = [r for r in book if r["role"] == "reader"]
    assert len(jobs) == len(writers) == 952
    previous = {}
    for job in jobs:
        upto = datetime.fromisoformat(job["at"])
        last = upto
        for i, slot in enumerate(reversed(job["prior"])):
            w = writers[slot]
            key = job["id"], w["id"]
            start = datetime.fromisoformat(w["at"])
            assert start <= last and start < upto
            assert start.timestamp() == authors[key[1]]["available"]
            last = start
            assert job["project"] == w["project"] and key not in previous
            r = reviews.get(key, {})
            previous[key] = dict(
                id=job["id"],
                earlier=w["id"],
                project=w["project"],
                available=w["at"],
                opened=job["at"],
                days=(upto - start).days,
                newer=i,
                decision=r.get("assessment", "unrated"),
                reviewed=int(bool(r)),
                automatic=int(r.get("automatic", 0)),
                regional=int(r.get("regional", 0)),
            )
    assert len(previous) == 19398 and set(reviews) <= previous.keys()
    assert {k[1] for k in previous} == authors.keys()
    assert {
        k for k, r in previous.items() if r["decision"] in ("preserve", "revise")
    } == decisions.keys()
    return previous


def ids(seq, key):
    return {r[key] for r in seq}


def group(seq):
    return dict(
        n=len(seq),
        jobs=len(ids(seq, "id")),
        releases=len(ids(seq, "earlier")),
        projects=len(ids(seq, "project")),
    )


def partition(seq):
    return dict(
        all=group(seq),
        reviewed=group([r for r in seq if r["reviewed"]]),
        preserve=group([r for r in seq if r["decision"] == "preserve"]),
        revise=group([r for r in seq if r["decision"] == "revise"]),
    )


def by(seq, scale, bounds, fn):
    result = {}
    for a, b in zip([0] + bounds, bounds + [None]):
        band = [r for r in seq if r[scale] >= a and (b is None or r[scale] < b)]
        result[str(a)] = fn(band)
    return result


def screen(seq, scale, cutoff):
    dropped = [r for r in seq if r[scale] >= cutoff]
    left = [r for r in seq if r[scale] < cutoff]
    tally = dict(pairs=len(seq), remove=len(dropped))
    for state in ("preserve", "revise"):
        of = [r for r in seq if r["decision"] == state]
        keep = [r for r in left if r["decision"] == state]
        tally[state] = dict(
            n=len(of),
            remove=len(of) - len(keep),
            jobs=len(ids(of, "id")),
            lost=len(ids(of, "id") - ids(keep, "id")),
        )
    return tally


def screens(seq, projects):
    return dict(
        days={str(t): screen(seq, "days", t) for t in DAYS},
        newest={str(t): screen(seq, "newer", t) for t in NEWER[1:]},
        alone={k: screen([x for x in seq if x["project"] == k], "days", 90) for k in projects},
        omit={k: screen([x for x in seq if x["project"] != k], "days", 90) for k in projects},
    )


def history(seq):
    projects = sorted(ids(seq, "project"))
    dec = [r for r in seq if r["decision"] in ("preserve", "revise")]
    early = defaultdict(list)
    for r in dec:
        early[r["earlier"]].append(r)
    mixed = [k for k, v in early.items() if len(ids(v, "decision")) == 2]
    return dict(
        totals=partition(seq),
        days=by(seq, "days", DAYS, partition),
        newer=by(seq, "newer", NEWER, partition),
        multiple=sum(len(v) >= 2 for v in early.values()),
        both=sorted(mixed),
        median_days={
            state: median(r["days"] for r in dec if r["decision"] == state)
            for state in ["preserve", "revise"]
        },
        routes={
            route: screens([r for r in seq if r[route]], projects)
            for route in ("reviewed", "automatic", "regional")
        },
    )


def predictions(prior):
    records = read(P / "forecast-cases.csv")
    assert len(records) == 411
    marked = {}
    for r in records:
        k = r["id"], r["earlier"]
        assert k not in marked and r["kind"] == prior[k]["decision"]
        marked[k] = dict(
            **prior[k],
            strict=int(r["strict"]),
            automatic_w=int(r["chosen_read"]),
            regional_w=int(r["chosen_lookup"]),
        )
    eligible = [r for r in marked.values() if r["decision"] == "preserve"]
    assert len(eligible) == 347

    def paths(seq):
        clean = [r for r in seq if r["strict"]]
        return dict(
            eligible=group(seq),
            strict=group(clean),
            read=group([r for r in clean if r["automatic_w"]]),
            lookup=group([r for r in clean if r["regional_w"]]),
        )

    return dict(all=paths(eligible), days=by(eligible, "days", DAYS, paths))


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--before", action="store_true")
    a.add_argument("--write", action="store_true")
    opts = a.parse_args()
    prior = timeline()
    seq = list(prior.values())
    out = history(seq)
    rated = [r for r in seq if r["reviewed"]]
    assert len(rated) == 1924
    assert sum(r["automatic"] for r in seq) == 158 and sum(r["regional"] for r in seq) == 922
    emit(P / "age-pairs.csv", csv_text(rated), opts.write)
    emit(P / "age-results.json", encode(out), opts.write)
    print(
        "Days",
        [
            (k, tuple(row[t]["n"] for t in ("all", "reviewed", "preserve", "revise")))
            for k, row in out["days"].items()
        ],
    )
    print("At least two decisions", out["multiple"], "both types", len(out["both"]))
    if not opts.before:
        fit = predictions(prior)
        emit(P / "age-forecast.json", encode(fit), opts.write)
        print("Strictly supported and on read", fit["all"]["read"])


if __name__ == "__main__":
    main()
