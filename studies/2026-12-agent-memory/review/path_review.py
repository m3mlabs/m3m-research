"""Coverage and contract content beyond the strong search baseline."""

import csv
import hashlib
import io
import statistics
from collections import Counter, defaultdict

if __package__:
    from .portfolios import P, emit, encode, read, read_all
else:
    from portfolios import P, emit, encode, read, read_all

DESIGN = "path-review.jsonl"
LABELS = ["preserve", "revise", "pointer", "unrelated", "uncertain"]


def key(r):
    return r["id"], r["earlier"]


def digest(mode, pair):
    return hashlib.sha256("|".join([mode, *pair]).encode()).digest()


def frame():
    comparison = {key(r): r for r in read(P / "git-route-coverage.csv")}
    old = {key(r): r for r in read(P / "exposure-review.csv")}
    sample = {
        key(r): r
        for r in read(P / "path-history-pairs.csv")
        if r["file_index"] == "1" and comparison[key(r)]["also_recent"] == "0"
    }
    assert len(sample) == 1025 and len(old) == 232
    fresh = set(sample).difference(old)
    assert len(fresh) == 1013
    checks = sorted(set(old).difference(sample), key=lambda q: digest("check", q))[:64]
    todo = sorted(fresh.union(checks), key=lambda q: digest("interleave", q))
    assert len(todo) == 1077
    return sample, old, set(checks), todo


def labels(folder="path-ratings"):
    out = []
    for file in sorted((P / folder).glob("*.tsv")):
        with file.open() as f:
            batch = list(csv.reader(f, delimiter="\t"))
        assert file.name == f"case-{len(out) + 1:04}.tsv", file
        for no, category, where, links, reason in batch:
            assert int(no) == len(out) + 1 and category in LABELS
            assert len(reason) > 35 and reason.endswith(".")
            assert (
                where in {"code", "discussion", "request", "uncertain", "history"}
                if category in LABELS[:2]
                else where == "-"
            )
            assert {ref[0] for ref in links.split()} >= {"G", "R", "L"}
            out.append([no, category, where, links, reason])
    return out


def contingent(control):
    def cross(mode):
        counts = defaultdict(Counter)
        for before, after in control:
            counts[mode(before)][mode(after)] += 1
        n = sum(sum(r.values()) for r in counts.values())
        return dict(n=n, match=sum(r[k] for k, r in counts.items()), table=dict(counts))

    return dict(
        all=cross(str),
        action=cross(lambda k: "yes" if k in LABELS[:2] else "no"),
        revision=cross(lambda k: "yes" if k == "revise" else "no"),
    )


def detail(rows):
    decisions = [r for r in rows if r["assessment"] in LABELS[:2]]
    high = decisions + [r for r in rows if r["assessment"] == "uncertain"]
    return dict(
        n=len(rows),
        jobs=len({r["id"] for r in rows}),
        projects=len({r["project"] for r in rows}),
        labels=Counter(r["assessment"] for r in rows),
        support=Counter(r["support"] for r in decisions),
        decisions=len(decisions),
        upper=len(high),
        decision_jobs=len({r["id"] for r in decisions}),
        upper_jobs=len({r["id"] for r in high}),
        unresolved=sum(r["unresolved"] for r in rows),
        items_per_decision=len(rows) / len(decisions) if decisions else None,
        rate=len(decisions) / len(rows) if rows else None,
    )


def report(rows):
    selected = [r for r in rows if r["regional"]]
    rest = [r for r in rows if not r["regional"]]
    assert len(selected) == 497 and len(rest) == 528
    measures = {"all": detail(rows), "lookup": detail(selected), "others": detail(rest)}
    for label, values in [("lookup", selected), ("others", rest)]:
        for state in [0, 1]:
            measures[label + ("_unresolved" if state else "_settled")] = detail(
                [r for r in values if r["unresolved"] == state]
            )
    cases = defaultdict(lambda: [[], []])
    for r in rows:
        cases[r["project"], r["id"]][r["regional"]].append(int(r["assessment"] in LABELS[:2]))
    contrast = [
        (p, statistics.mean(x) - statistics.mean(y)) for (p, _), (y, x) in cases.items() if x and y
    ]
    assert len(contrast) == 135 and len(cases) == 272
    total = measures["all"]["decisions"]
    return dict(
        groups=measures,
        matched=len(contrast),
        within=statistics.mean(x for _, x in contrast),
        kept=measures["lookup"]["decisions"] / total if total else None,
        dropped={
            name: statistics.mean(x for p, x in contrast if p != name)
            for name in sorted({p for p, _ in contrast})
        },
    )


def build():
    sample, old, checks, todo = frame()
    source = read(P / DESIGN)
    codes = labels()
    assert len(source) == len(codes) == len(todo)
    citations = defaultdict(list)
    for line in read(P / "path-review-evidence.jsonl"):
        citations[line["number"]].append(line["ref"])
    evidence = {}
    control = []
    cols = ["assessment", "support", "evidence", "interpretation"]
    for i, (r, label, pair) in enumerate(zip(source, codes, todo), 1):
        assert key(r) == pair and int(r["number"]) == i and label[3].split() == citations[i]
        evidence[pair] = dict(**r, **dict(zip(cols, label[1:])))
        if pair in checks:
            control.append((old[pair]["assessment"], label[1]))
    assert len(control) == 64
    pairs = read_all(read(P / "accumulation.jsonl"), True)[2]
    info = {(r["id"], r["prior"]): r["wider"] for r in pairs}
    rows = []
    for k in sorted(sample):
        prev = k in old
        x = old[k] if prev else evidence[k]
        assert info[k]["lookup"] == bool(int(sample[k]["regional"]))
        out = {
            k: x[k]
            for k in [
                "id",
                "earlier",
                "project",
                "number",
                "sha256",
                "issue",
                "pr",
                "earlier_issue",
                "earlier_pr",
                *cols,
            ]
        }
        out.update(
            earlier_review=int(prev),
            unresolved=int(info[k]["unresolved"]),
            regional=int(info[k]["lookup"]),
        )
        rows.append(out)
    details = report(rows)
    details["consistency"] = contingent(control)
    return rows, details


def publish(write):
    output, data = build()
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(output[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(output)
    emit(P / "path-review-results.json", encode(data), write)
    emit(P / "path-review.csv", buf.getvalue(), write)
    print(len(output), "pairs", data["consistency"]["all"]["match"], "of 64 identical labels")
    for tag in ["lookup", "others"]:
        print(tag, data["groups"][tag])


if __name__ == "__main__":
    publish(False)
