"""Post hoc W parser sensitivity. Preserve the primary rows and reuse unchanged projects."""

import argparse
import re
from collections import Counter

if __package__:
    from . import forecast as base
    from . import prediction as audit
    from .portfolios import P, emit, encode, read
else:
    import forecast as base
    import prediction as audit
    from portfolios import P, emit, encode, read


def labels(q, d, scores, extra):
    basis = sorted(extra, key=lambda k: audit.digest("basis", k))
    pairs = sorted((p for p in d if p[1] in extra), key=lambda p: audit.digest("match", *p))
    assert len(basis) == len(pairs) == 20
    assert len({p[1] for p in pairs}) == 9
    assert Counter(d[p]["assessment"] for p in pairs) == {"preserve": 18, "revise": 2}
    for i, k in enumerate(basis, 1):
        assert scores[k]["message"] and int(scores[k]["location"]) in q[k]["menu"]
    return basis, pairs


def recode():
    q, paths, d, _ = audit.plan()
    scores = audit.assess_writers(q)
    extra = set()
    keys = [k for k, v in scores.items() if v["status"] in ("format", "capped")]
    f = read(P / "syntax-responses.jsonl")
    assert [v["id"] for v in f] == keys
    assert Counter(v["prefix"] for v in f if v["finish"] == "stop") == {
        "skip": 143,
        "save": 21,
        "other": 16,
    }
    for v in f:
        k = v["id"]
        old = scores[k]
        assert v["response"] == old["response"] and v["finish"] == old["finish"]
        if not v["accepted"]:
            continue
        assert old["status"] == "format" and v["prefix"] == "save"
        assert 0 < v["words"] <= 65 and 12 <= v["chars"] <= 760
        assert re.fullmatch("[0-9a-f]{64}", v["message"])
        j = v["choice"]
        assert 0 <= j < len(q[k]["menu"])
        assert v["location"] == q[k]["menu"][j]
        scores[k] = dict(old, status="save", message=v["message"], choice=j, location=v["location"])
        extra.add(k)
    basis, pairs = labels(q, d, scores, extra)
    return q, paths, d, scores, basis, pairs


def marked(stage, d, scores, order):
    result = audit.read_reviews(stage, "syntax")
    assert len(result) == len(order)
    for row, key in zip(result, order):
        if stage == "basis":
            k = key
            site = int(scores[k]["choice"]) + 1
            assert f"S{site}" in {p.split(".")[0] for p in row["refs"].split()}
        else:
            job, k = key
            row.update(id=job, assessment=d[key]["assessment"])
            assert (row["scope"] == "na") == (d[key]["assessment"] == "preserve")
            if row["grade"] not in ("states", "hints"):
                assert row["scope"] in ("neutral", "na")
        row.update(earlier=k, digest=scores[k]["message"])
    return result


def grade(stage, write):
    q, _, d, scores, basis, pairs = recode()
    rows = marked(stage, d, scores, basis if stage == "basis" else pairs)
    refs = read(P / ("syntax-" + stage + ".jsonl"))
    assert all(re.fullmatch("[0-9a-f]{64}", x["sha256"]) for x in refs)
    assert [(x["number"], x["ref"]) for x in refs] == [
        (r["number"], ref) for r in rows for ref in r["refs"].split()
    ]
    emit(P / ("syntax-" + stage + ".csv"), audit.csv_text(rows), write)
    return rows


def coverage(d, olds):
    return {
        kind: base.size([k for k, v in d.items() if k[1] in olds and v["assessment"] == kind])
        for kind in ("preserve", "revise")
    }


def summarize(write):
    q, paths, d, scores, basis, pairs = recode()
    original = audit.assess_writers(q)
    before = {k for k in original if original[k]["status"] == "save"}
    any_failure = {k for k in original if original[k]["status"] in ("format", "capped")}
    skip_prefix = {x["id"] for x in read(P / "syntax-responses.jsonl") if x["prefix"] == "skip"}
    bounds = {
        key: coverage(d, ids)
        for key, ids in [
            ("original", before),
            ("expanded", before | set(basis)),
            ("other_failures", before | (any_failure - skip_prefix)),
            ("all_failures", before | any_failure),
        ]
    }
    print("Potential coverage if all statements were perfect", bounds)
    if not write and not (P / "syntax-results.json").exists():
        raise FileNotFoundError("Missing syntax results")
    support = grade("basis", write)
    point = grade("match", write)
    prior = audit.check("basis")
    all_basis = {r["earlier"]: r for r in prior if r["first"] == r["number"]}
    all_basis.update({r["earlier"]: r for r in support})
    all_match = {(r["id"], r["earlier"]): r for r in audit.check("match") + point}
    assert len(all_match) == 26
    texts = audit.fields(read(P / "forecast-text.jsonl") + read(P / "syntax-text.jsonl"))
    altered = {q[k]["project"] for k in basis}
    replays = {r["project"]: r for r in read(P / "forecast-replay.jsonl")}
    changed = read(P / "syntax-replay.jsonl")
    assert [r["project"] for r in changed] == sorted(altered)
    replays.update({r["project"]: r for r in changed})
    reach, saved, pressure, _, jobs = base.transport(
        q, scores, paths, trials=list(replays.values()), texts=texts
    )
    cases = list(base.transmission(d, all_basis, all_match, scores, saved, reach))
    outside = [pair for pair in reach if pair not in paths]
    out = dict(
        bounds=bounds,
        extra=len(basis),
        changed_projects=len(altered),
        jobs=len(jobs),
        pressure=pressure,
        included={p: len(saved[p]) for p in saved},
        support=Counter(r["grade"] for r in support),
        location=Counter(r["detail"] for r in support),
        relation=Counter(r["grade"] for r in point),
        returns={
            p + "_" + c: dict(
                all=base.size([t for t, r in reach.items() if r[p + "_" + c]]),
                outside=base.size([t for t in outside if reach[t][p + "_" + c]]),
            )
            for p in base.POLICIES
            for c in base.ROUTES
        },
        **{
            kind: base.funnel([r for r in cases if r["kind"] == kind])
            for kind in ("preserve", "revise")
        },
    )
    emit(P / "syntax-results.json", encode(out), write)
    emit(P / "syntax-reach.csv", audit.csv_text([reach[k] for k in sorted(reach)]), write)
    emit(P / "syntax-cases.csv", audit.csv_text([r for r in cases if r["save"]]), write)
    print("Checked", len(jobs), "jobs in", len(replays), "projects")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", nargs="?", choices=("basis", "match", "results"), default="results")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    if args.stage == "results":
        summarize(args.write)
    else:
        print(len(grade(args.stage, args.write)), "judgments")
