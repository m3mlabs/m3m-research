"""Inventory the seven readings of ordered release and request pairs.

This retrospective tally never replaces a primary reading in an individual analysis.
Identification of overlap uses release and request identifiers, independent of labels.
"""

import argparse
import statistics
from collections import Counter, defaultdict

if __package__:
    from .age import timeline
    from .inspection import CODING, LINKS, csv_text, report
    from .path_review import LABELS, P, contingent, emit, encode, key, labels, read
else:
    from age import timeline
    from inspection import CODING, LINKS, csv_text, report
    from path_review import LABELS, P, contingent, emit, encode, key, labels, read


READS = {
    "path-review": "path-ratings",
    "inspection": "inspection-ratings",
    "alerts": "alerts",
    "issue-screen": "request-ratings",
    "file-control": "control-ratings",
}
TRACE = ("checkout", "earlier_commit", "later_commit")
YES = LABELS[:2]


def ratings():
    # Five empty nominations have no source. The last 15 exposure entries copy D.
    for name in ("content", "exposure"):
        entries = read(P / (name + "-review.csv"))
        if name == "exposure":
            assert len(entries) == 232
            entries = entries[:217]
        for r in entries:
            if r["earlier"]:
                yield name, r
    for name, folder in READS.items():
        batch = read(P / (name + ".jsonl"))
        codes = labels(folder)
        assert len(batch) == len(codes)
        for r, (number, *values) in zip(batch, codes):
            assert r["number"] == int(number)
            yield name, dict(r, **dict(zip(CODING, values)))


def summarize(seq):
    rows = list(seq)
    actions = [r for r in rows if r["assessment"] in YES]
    counts = Counter(r["earlier"] for r in actions)
    return dict(
        **report(rows),
        projects=len({r["project"] for r in actions}),
        releases=len(counts),
        frequency={str(k): n for k, n in Counter(counts.values()).items()},
        repeated=sum(n > 1 for n in counts.values()),
        days=statistics.median(float(r["age_days"]) for r in actions),
        year=sum(float(r["age_days"]) >= 365 for r in actions),
    )


def build():
    queue = {r["id"]: r for r in read(P / "nomination-jobs.csv")}
    calendar = timeline()
    assert len(queue) == 952
    docs = defaultdict(list)
    names = {}
    for name, r in ratings():
        # The dataset retains older project slugs, the queue uses their GitHub redirects.
        current = queue[r["id"]]["project"]
        assert names.setdefault(r["project"], current) == current
        assert r["id"].startswith(r["project"].replace("/", "__") + "-")
        assert float(r["age_days"]) >= 0
        docs[key(r)].append(dict(r, reading=name))
    assert len(set(names.values())) == len(names)
    count = sum(map(len, docs.values()))
    assert len(docs) == 3966 and count == 4544
    earlier, later = [], []
    first = []
    for pair, group in sorted(docs.items()):
        r = group[0]
        assert len({q["reading"] for q in group}) == len(group)
        assert all(
            str(q[k]) == str(r[k])
            for q in group
            for k in ("project", "issue", "pr", "earlier_pr", "earlier_issue", *TRACE)
        )
        assert all(abs(float(q["age_days"]) - float(r["age_days"])) < 1e-6 for q in group)
        old = {x["reading"]: x for x in group}
        if "alerts" in old and r["reading"] == "alerts" and len(group) > 1:
            earlier.append((r["assessment"], group[1]["assessment"]))
        for q in group[1:]:
            later.append((r["assessment"], q["assessment"]))
        out = {k: r[k] for k in (*LINKS, *TRACE, *CODING, "age_days", "reading")}
        out.update(
            calendar=int(pair in calendar),
            readings=len(group),
            stages="|".join(q["reading"] for q in group),
            numbers="|".join(str(q["number"]) for q in group),
            labels="|".join(q["assessment"] for q in group),
            support_sequence="|".join(q["support"] for q in group),
            repeated=int(len(group) > 1),
            agreement=int(all(q["assessment"] == r["assessment"] for q in group)),
            binary_agreement=int(
                all((q["assessment"] in YES) == (r["assessment"] in YES) for q in group)
            ),
        )
        first.append(out)
    assert len(earlier) == 70 and len(later) == 578
    # Some checks are enriched for particular classes. No extrapolation.
    data = {
        "readings": count,
        "names": {k: v for k, v in names.items() if k != v},
        "first": summarize(first),
        "last": summarize(group[-1] for group in docs.values()),
        "calendar": summarize(r for r in first if r["calendar"]),
        "stable": summarize(r for r in first if r["agreement"]),
        "binary_stable": summarize(r for r in first if r["binary_agreement"]),
        "reread": summarize(r for r in first if r["repeated"]),
        "comparisons": contingent(later),
        "alerts_again": contingent(earlier),
        "cross_file": summarize(r for r in first if queue[r["id"]]["stratum"] == "lead"),
    }
    assert data["first"]["decisions"] == 532 and data["first"]["with_any"] == 302
    assert data["first"]["support"] == {"code": 414, "request": 99, "discussion": 19}
    return first, data


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    out, stats = build()
    emit(P / "inventory.csv", csv_text(out), args.write)
    emit(P / "inventory.json", encode(stats), args.write)
    print("Unique earlier change and later request pairs", stats["first"])
    print("First to subsequent binary agreement", stats["comparisons"]["action"])
