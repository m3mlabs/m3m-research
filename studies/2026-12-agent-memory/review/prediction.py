"""Decode the masked release reviews separately from later retrieval outcomes."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from datetime import datetime
from random import Random

if __package__:
    from .portfolios import P, emit, read
else:
    from portfolios import P, emit, read


def digest(*values):
    return hashlib.sha256("|".join(map(str, values)).encode()).hexdigest()


def fields(seq):
    rows = list(seq)
    by_id = {r["id"]: r for r in rows}
    assert len(rows) == len(by_id)
    return by_id


def plan():
    earlier = fields(w for z in read(P / "accumulation.jsonl") for w in z["writers"])
    authors = fields(read(P / "forecast.jsonl"))
    eligible = fields(
        r
        for r in read(P.parent / "results/replay-stream.jsonl")
        if r["role"] == "writer" and r["tree"] == "checked"
    )
    order = sorted(authors)
    Random(4186758).shuffle(order)
    assert len(earlier) == len(authors) == 898 and earlier.keys() == authors.keys()
    assert order == list(authors)
    for k, rec in authors.items():
        source = earlier[k]
        original = eligible[k]
        assert rec["commit"] == source["commit"] == original["commit"]
        assert rec["slot"] == source["slot"] == original["slot"]
        assert rec["project"] == original["project"]
        assert (
            rec["latest"] <= rec["available"] == datetime.fromisoformat(original["at"]).timestamp()
        )
        assert rec["spans"] == source["wider"]["spans"] and rec["tokens"] <= 6144
        assert rec["menu"] == sorted(
            range(len(rec["spans"])), key=lambda j: digest("site", rec["slot"], rec["spans"][j])
        )
        assert rec["seed"] == int(digest("seed", rec["slot"])[:7], 16)
    assert sum(bool(r["menu"]) for r in authors.values()) == 867
    earlier_tasks = read(P / "inspection-pairs.csv")
    pairs = {(r["id"], r["earlier"]): r for r in earlier_tasks if int(r["calendar"])}
    assert len(pairs) == 1924
    decisions = {k: r for k, r in pairs.items() if r["assessment"] in ("preserve", "revise")}
    assert Counter(r["assessment"] for r in decisions.values()) == {"preserve": 347, "revise": 64}
    assert len({p[1] for p in decisions}) == 239 and len({p[0] for p in decisions}) == 245
    sample = set(sorted(authors, key=lambda k: digest("integration", k))[:256])
    return authors, pairs, decisions, sample


def assess_writers(authors):
    scores = fields(read(P / "forecast-writers.csv"))
    assert list(scores) == list(authors)
    missing = False
    for k, row in scores.items():
        q = authors[k]
        assert row["slot"] == q["slot"] and row["project"] == q["project"]
        assert int(row["count"]) == len(q["spans"])
        assert (row["status"] == "no_site") == (not q["menu"])
        if row["status"] == "no_site":
            continue
        if row["status"] == "missing":
            missing = True
            continue
        assert not missing and q["input"] == row["input_hash"] and q["tokens"] == int(row["input"])
        assert 0 < int(row["output"]) <= 192
        assert row["status"] in ("skip", "capped", "format", "site", "save")
        assert (row["status"] == "capped") == (row["finish"] == "token_cap")
        if row["status"] == "save":
            assert q["menu"][int(row["choice"])] == int(row["location"])
            assert row["message"] != digest("")
        else:
            assert row["message"] == digest("") and not (row["choice"] or row["location"])
    return scores


def presentation(decisions, sample, saved):
    keep = (sample | {old for _, old in decisions}) & set(saved)
    repeat = sorted(keep, key=lambda k: digest("repeat-author", k))[:32]
    early = [(k, 0) for k in keep] + [(k, 1) for k in repeat]
    early.sort(key=lambda t: digest("order-author", *t))
    late = sorted((p for p in decisions if p[1] in saved), key=lambda t: digest("order-match", *t))
    return early, late


def read_reviews(stage, folder="forecasts"):
    assert stage in ("basis", "match")
    rows = []
    for path in sorted((P / folder).glob(stage + "-*.tsv")):
        assert path.name == stage + f"-{len(rows) + 1:04}.tsv"
        with path.open(encoding="utf-8") as f:
            for values in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                no, a, b, c, refs, why = values
                assert int(no) == len(rows) + 1 and len(why) > 30 and why.endswith("."), no
                evidence = refs.split()
                assert all(
                    re.fullmatch(r"[IDT][1-9]\d*|S[1-8](?:\.[1-9]\d*)?", v) for v in evidence
                ), no
                if stage == "basis":
                    assert a in ("supported", "exceeds", "wrong", "thin")
                    assert b in ("direct", "near", "remote") and c == "-" and evidence
                else:
                    assert a in ("states", "hints", "opposes", "other")
                    assert b in (("yes", "no") if a in ("states", "hints") else ("-",))
                    assert b != "yes" or evidence
                    assert c in ("na", "boundary", "check", "carry", "neutral")
                rows.append(dict(number=int(no), grade=a, detail=b, scope=c, refs=refs, reason=why))
    return rows


def check_reviews(stage, partial=False):
    authors, _, decisions, sample = plan()
    scores = assess_writers(authors)
    saves = {k for k, r in scores.items() if r["status"] == "save"}
    early, late = presentation(decisions, sample, saves)
    order = early if stage == "basis" else late
    rows = read_reviews(stage)
    assert len(rows) <= len(order) and (partial or len(rows) == len(order))
    position = {}
    for i, (pair, r) in enumerate(zip(order, rows), 1):
        if stage == "basis":
            k = pair[0]
            site = int(scores[k]["choice"]) + 1
            assert ("S" + str(site)) in {s.split(".")[0] for s in r["refs"].split()}, i
            first = position.setdefault(k, i)
            r.update(earlier=k, first=first, sample=int(k in sample))
        else:
            k = pair[1]
            v = decisions[pair]
            assert (v["assessment"] == "preserve") == (r["scope"] == "na"), i
            if r["grade"] not in {"states", "hints"}:
                assert r["scope"] in ("neutral", "na"), i
            r.update(id=pair[0], earlier=k, assessment=v["assessment"])
        r.update(digest=scores[k]["message"])
    return rows


def csv_text(rows):
    import io

    if not rows:
        return ""
    out = io.StringIO()
    wr = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    wr.writeheader()
    wr.writerows(rows)
    return out.getvalue()


def check(stage, write=False):
    items = check_reviews(stage)
    refs = {
        (int(v["number"]), v["ref"]): v["sha256"]
        for v in read(P / ("forecast-" + stage + ".jsonl"))
    }
    assert sorted(refs.keys()) == sorted((r["number"], v) for r in items for v in r["refs"].split())
    assert all(re.fullmatch("[0-9a-f]{64}", sig) for sig in refs.values())
    emit(P / ("forecast-" + stage + ".csv"), csv_text(items), write)
    return items


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["plan", "writers", "basis", "match"])
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    q, _, d, s = plan()
    print("Calendar", len(q), "integrations", len(d), "decisions", len(s), "sample")
    if a.phase != "plan":
        results = assess_writers(q)
        print(Counter(r["status"] for r in results.values()))
    if a.phase in ("basis", "match"):
        marked = check(a.phase, a.write)
        print(len(marked), Counter(r["grade"] for r in marked))
