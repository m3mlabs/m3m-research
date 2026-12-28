"""Measure delayed and newly identified decisions in the complete review queues."""

import argparse
from collections import Counter

if __package__:
    from .change_review import METHODS, P, csv_text, emit, encode, key, read
    from .path_review import digest, labels
else:
    from change_review import METHODS, P, csv_text, emit, encode, key, read
    from path_review import digest, labels

LIST = "alerts.jsonl"
FIELDS = ("assessment", "support", "evidence", "interpretation")
ALL = ("files", "proposal", "raised")


def flag(r, name):
    return r[name] == "1"


def needed():
    rows = {key(r): r for r in read(P / "changes-cases.csv")}
    original = {key(r): r for r in read(P / "inspection-pairs.csv") if r["calendar"] == "1"}
    assert len(rows) == 19398 and len(original) == 1924 and original.keys() <= rows.keys()
    queues = {k for k, r in rows.items() if any(flag(r, q) for q in ALL)}
    older = {}
    for f in ("inspection-pairs", "exposure-review", "content-review"):
        for r in read(P / (f + ".csv")):
            if key(r) not in original and key(r) in queues:
                older.setdefault(key(r), (f, r))
    new = queues - original.keys() - older.keys()
    repeat = set()
    for kind, count in (("revise", 64), ("preserve", 64), ("pointer", 32), ("unrelated", 32)):
        keys = [p for p, r in original.items() if r["assessment"] == kind]
        repeat.update(sorted(keys, key=lambda p: digest("confirm", p))[:count])
    assert len(repeat) == 192
    return (
        rows,
        original,
        older,
        queues,
        repeat,
        sorted(new | repeat, key=lambda p: digest("alert", p)),
    )


def summarize():
    scores, original, older, queues, repeat, ordered = needed()
    assignments = read(P / LIST)
    marks = labels("alerts")
    lines = [*read(P / "alert-evidence.jsonl")]
    assert len(marks) == len(ordered) == len(assignments)
    assert [(r["number"], r["ref"]) for r in lines] == [
        (int(no), ref) for no, _, _, refs, _ in marks for ref in refs.split()
    ]
    fresh = {}
    records = []
    for position, (k, a, labels_) in enumerate(zip(ordered, assignments, marks), 1):
        assert k == key(a) and a["number"] == int(labels_[0]) == position
        prior = original[k]["assessment"] if k in repeat else "new"
        record = dict(**a, previous=prior, **dict(zip(FIELDS, labels_[1:])))
        fresh[k] = record
        records.append(record)
    ratings = {**original, **{k: r for k, (_, r) in older.items()}}
    extra = set(fresh) - repeat
    ratings.update({k: fresh[k] for k in extra})
    assert set(ratings) == queues | original.keys()
    added = queues - original.keys()
    cross = {
        kind: Counter(fresh[k]["assessment"] for k in repeat if original[k]["assessment"] == kind)
        for kind in ("preserve", "revise", "pointer", "unrelated")
    }
    revisions = {k for k in repeat if original[k]["assessment"] == "revise"}
    retained = {k for k in revisions if fresh[k]["assessment"] == "revise"}
    found = {k for k in repeat - revisions if fresh[k]["assessment"] == "revise"}
    assert len(revisions) == 64
    measured = {}
    for method in METHODS:
        pool = {k for k, r in scores.items() if flag(r, method)}
        assert set(ratings) >= pool
        y = {k for k in pool if ratings[k]["assessment"] == "revise"}
        x = {k for k in pool if ratings[k]["assessment"] == "preserve"}
        missing = pool - original.keys()
        measured[method] = dict(
            volume=len(pool),
            assessments=Counter(ratings[k]["assessment"] for k in pool),
            extra=Counter(ratings[k]["assessment"] for k in missing),
            revised_jobs=len({k[0] for k in y}),
            preserved_jobs=len({k[0] for k in x}),
            records_per_revision=len(pool) / len(y) if y else None,
            records_per_decision=len(pool) / (len(y) + len(x)) if (y | x) else None,
            revisited=len(y & retained),
            sampled=len(pool & found),
        )
    summary = dict(
        n=len(queues),
        total_repeated=len(repeat),
        all_new=len(added),
        added=Counter(ratings[k]["assessment"] for k in added),
        existing=Counter(f for f, r in older.values()),
        agreement=cross,
        exact=sum(fresh[k]["assessment"] == original[k]["assessment"] for k in repeat),
        repeated_revision=len(retained),
        repeat_lost=sorted(retained - {k for k in retained if flag(scores[k], "raised")}),
        other_revisions=len(found),
        methods=measured,
    )
    return records, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    records, summary = summarize()
    emit(P / "alert-ratings.csv", csv_text(records), write)
    emit(P / "alert-results.json", encode(summary), write)
    print("Added", summary["added"], "repeat agreement", summary["agreement"])
    for k, m in summary["methods"].items():
        print(k, m["volume"], m["assessments"], m["revisited"])
