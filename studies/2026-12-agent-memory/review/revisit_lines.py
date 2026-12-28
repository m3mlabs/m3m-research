"""Recalculate the direct overlap with prior changes and compare repeated judgments."""

import argparse
import re
from collections import Counter, defaultdict

if __package__:
    from .attribution import check
    from .inspection import CODING, LINKS, csv_text, report
    from .path_review import P, contingent, digest, emit, encode, key, labels, read
else:
    from attribution import check
    from inspection import CODING, LINKS, csv_text, report
    from path_review import P, contingent, digest, emit, encode, key, labels, read


def positions(f):
    """Old buffer positions consumed by direct deletions, with no added context."""
    lines = {i for first, n in f["hunks"] for i in range(first, first + n)}
    owned = {
        i: owner for first, last, owner in f["runs"] for i in range(first, last + 1) if i in lines
    }
    assert owned.keys() == lines
    assert Counter(owned.values()) == check(f)[0]
    return owned


def frame():
    previous = {r["id"]: r for r in read(P / "attribution.jsonl")}
    cases = {key(r): r for r in read(P / "inventory.csv")}
    originals = {j["id"]: j for j in read(P / "revisit-lines.jsonl")}
    assert len(originals) == 712 and set(originals) == {k[0] for k in cases}
    owners = defaultdict(list)
    counts = Counter()
    for job, present in originals.items():
        old = previous[job]
        assert all(present[c] == old[c] for c in ("head", "parent"))
        seen = {f["path"]: f for f in old["files"]}
        paths = [f["path"] for f in present["files"]]
        assert paths == sorted(set(paths))
        for f in present["files"]:
            if f["path"] in seen:
                assert f == seen[f["path"]]
                counts["rechecked"] += 1
            counts["paths"] += 1
            counts["zero"] += int(not f["deleted"])
            counts["binary"] += int(f["binary"])
            counts["lines"] += f["deleted"]
            for i, owner in positions(f).items():
                owners[job, owner].append([f["path"], i])
    triggers = {}
    for k, r in cases.items():
        assert r["later_commit"] == originals[k[0]]["head"]
        candidates = owners[k[0], r["earlier_commit"]]
        if candidates:
            triggers[k] = sorted(candidates)
    keys = sorted(triggers, key=lambda k: digest("removed", k))
    assert counts["paths"] == 2902 and len(cases) == 3966
    return cases, keys, triggers, counts


def schedule():
    cases, keys, triggers, counts = frame()
    todo = read(P / "revisit.jsonl")
    assert len(keys) == len(todo)
    for i, (k, r) in enumerate(zip(keys, todo), 1):
        assert key(r) == k and r["sha256"] == cases[k]["sha256"] and i == r["number"]
        assert sorted([path, n] for _, path, n in r["removed"]) == triggers[k]
        assert len({m for m, *_ in r["removed"]}) == len(r["removed"])
        assert all(re.fullmatch("L[1-9][0-9]*", m) for m, *_ in r["removed"])
    return cases, todo, counts


def build():
    cases, todo, counts = schedule()
    codes = labels("line-ratings")
    assert len(codes) == len(todo)
    evidence = defaultdict(list)
    for r in read(P / "revisit-evidence.jsonl"):
        assert re.fullmatch("[a-f0-9]{64}", r["sha256"])
        evidence[r["number"]].append(r["ref"])
    assert set(evidence) == set(range(1, len(todo) + 1))
    rows = []
    replaced = cases.copy()
    for i, (r, t) in enumerate(zip(todo, codes), 1):
        assert int(t[0]) == i and t[3].split() == evidence[i]
        assert set(t[3].split()) & {m for m, *_ in r["removed"]}
        prior = cases[key(r)]
        row = {c: r[c] for c in LINKS}
        row.update(dict(zip(CODING, t[1:])))
        row.update(
            first=prior["assessment"],
            last=prior["labels"].split("|")[-1],
            prior=prior["labels"],
            agreement=int(prior["agreement"]),
            length=len(r["removed"]),
        )
        rows.append(row)
        replaced[key(r)] = row
    stats = dict(coverage=counts, full=report(list(replaced.values())), present=report(rows))
    for label in ("first", "last"):
        stats[label] = contingent([(r[label], r["assessment"]) for r in rows])
    for name, test in [
        ("consistent", lambda r: r["agreement"]),
        ("consistent_repeat", lambda r: r["agreement"] and "|" in r["prior"]),
        ("single", lambda r: "|" not in r["prior"]),
    ]:
        stats[name] = contingent([(r["first"], r["assessment"]) for r in rows if test(r)])
    return rows, stats


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--plan", action="store_true")
    a = p.parse_args()
    if a.plan:
        _, todo, counts = schedule()
        print("Checked", len(todo), "comparisons", counts)
    else:
        records, summary = build()
        emit(P / "revisit-checks.csv", csv_text(records), a.write)
        emit(P / "revisit-results.json", encode(summary), a.write)
        print(summary["first"], summary["full"])
