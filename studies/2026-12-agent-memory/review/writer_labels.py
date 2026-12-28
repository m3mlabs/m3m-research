"""Index the masked writer reviews without importing the return ledger."""

import argparse
from collections import Counter

if __package__:
    from .portfolios import emit
    from .prediction import csv_text, read_reviews
    from .writer_frame import P, assignments, calendar, hash_ok, panels, read, results
else:
    from portfolios import emit
    from prediction import csv_text, read_reviews
    from writer_frame import P, assignments, calendar, hash_ok, panels, read, results

PHASES = ("basis", "match", "again")


def scoring(mode):
    if mode == "again":
        return read_reviews("match", "authors/repeat")
    return read_reviews(mode, "authors")


def enrolled():
    authors, _, decisions, sample = calendar()
    assignments_ = assignments(authors)
    writers = results(authors, assignments_)[0]
    tasks = panels(writers)
    return authors, writers, tasks, decisions, sample


def labels(frame, mode, partial=False):
    _, writers, tasks, decisions, sample = frame
    order = tasks[mode]
    reviews = scoring(mode)
    assert len(reviews) <= len(order)
    if not partial:
        assert len(reviews) == len(order), (mode, len(reviews), len(order))
    earliest = {}
    for n, (r, pair) in enumerate(zip(reviews, order), 1):
        if mode == "basis":
            k = pair[0]
            site = str(writers[k]["choice"] + 1)
            assert "S" + site in {s.split(".")[0] for s in r["refs"].split()}, n
            r.update(earlier=k, first=earliest.setdefault(k, n), sample=int(k in sample))
        else:
            key, k = pair
            fact = decisions[pair]
            assert (fact["assessment"] == "preserve") == (r["scope"] == "na"), n
            if r["grade"] not in ("states", "hints"):
                assert r["scope"] in ("na", "neutral")
            r.update(id=key, earlier=k, assessment=fact["assessment"])
        assert not r["reason"].strip().endswith("..") and r["reason"][0].isupper(), n
        assert len(r["refs"].split()) == len(set(r["refs"].split())), n
        r.update(digest=writers[k]["message"])
    return reviews


def checked(frame, mode, write=False):
    review = labels(frame, mode)
    citations = read(P / f"author-{mode}.jsonl")
    assert [(v["number"], v["ref"]) for v in citations] == [
        (x["number"], h) for x in review for h in x["refs"].split()
    ]
    assert all(hash_ok(v["sha256"]) for v in citations)
    emit(P / f"author-{mode}.csv", csv_text(review), write)
    return review


def agreement(early, matches, again):
    first = {r["earlier"]: r for r in early if r["number"] == r["first"]}
    repeats = [r for r in early if r["number"] != r["first"]]
    old = {(r["id"], r["earlier"]): r for r in matches}

    def compare(rr, previous, name, fields):
        return dict(n=len(rr), **{k: sum(r[k] == previous[name(r)][k] for r in rr) for k in fields})

    return dict(
        support=compare(repeats, first, lambda r: r["earlier"], ("grade", "detail")),
        match=compare(again, old, lambda r: (r["id"], r["earlier"]), ("grade", "detail", "scope")),
        clean=sum(
            (v["grade"] == "states" and v["detail"] == "yes")
            == (
                old[v["id"], v["earlier"]]["grade"] == "states"
                and old[v["id"], v["earlier"]]["detail"] == "yes"
            )
            for v in again
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--until", choices=PHASES, default="again")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    frame = enrolled()
    rated = []
    for mode in PHASES:
        items = checked(frame, mode, a.write)
        print(mode, len(items), Counter(r["grade"] for r in items))
        rated.append(items)
        if mode == a.until:
            break
    if len(rated) == 3:
        print(agreement(*rated))
