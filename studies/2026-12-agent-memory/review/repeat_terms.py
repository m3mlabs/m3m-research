"""Compare repeat filtering on an earlier calendar, with a project-separated subset."""

import argparse
import math
import re
from collections import Counter, defaultdict

if __package__:
    from .move_sample import BINARY
    from .portfolios import P, emit, encode, read
    from .prediction import csv_text
else:
    from move_sample import BINARY
    from portfolios import P, emit, encode, read
    from prediction import csv_text

SOURCES = ("subject", "code")


def parse(s):
    path, loc = s.rsplit(":", 1)
    i, j = map(int, loc.split("-"))
    assert 1 <= i <= j
    return path, i, j


def frame():
    people = {
        w["id"]: (p["project"], w) for p in read(P / "accumulation.jsonl") for w in p["writers"]
    }
    events = {r["id"]: r for r in read(P / "attribution.jsonl")}
    pairs = read(P / "attribution-pairs.csv")
    projects = {q for q, w in people.values()}
    prior = {r["project"] for r in read(P / "upkeep-review.csv")}
    assert len(projects) == 48 and len(projects - prior) == 36 and len(pairs) == 2118
    for r in pairs:
        k, t = r["earlier"], r["id"]
        q, w = people[k]
        c = events[t]
        assert q in projects and w["commit"] == events[k]["head"]
        assert int(r["position"]) == c["position"] > events[k]["position"]
        assert int(r["prior_position"]) == events[k]["position"]
        paths = {parse(x)[0] for x in w["wider"]["registered"]}
        overlap = sorted(paths.intersection(f["path"] for f in c["files"]))
        assert bool(paths) and bool(overlap) == bool(int(r["files"]))
        yield q, w, c, r, overlap, q not in prior


def process():
    data = read(P / "repeat-words.jsonl")
    cases = list(frame())
    assert len(data) == len(cases)
    old, new = {}, {}
    for x, (q, w, c, r, overlap, separate) in zip(data, cases):
        assert x["id"] == c["id"] == r["id"] and x["earlier"] == w["id"]
        assert x["cli"] == BINARY and x["subject"]["n"] >= 0
        assert x["subject"]["size"] >= 0 and re.fullmatch("[a-f0-9]{64}", x["subject"]["sha"])
        origin = w["wider"]["registered"]
        assert len(origin) == len(x["registered"])
        assert Counter(parse(p)[0] for p in origin) == Counter(parse(s)[0] for s in x["registered"])
        if not w["wider"]["adjusted"]:
            assert x["registered"] == origin
        source = x["subject"], x["registered"]
        assert old.setdefault(x["earlier"], source) == source
        assert [a["file"] for a in x["files"]] == overlap
        for a in x["files"]:
            f = next(f for f in c["files"] if f["path"] == a["file"])
            assert a["diff"] == f["diff"] and a["removed"] == f["deleted"] and a["added"] >= 0
            assert a["code"]["n"] >= 0 and a["code"]["size"] >= 0
            assert re.fullmatch("[a-f0-9]{64}", a["code"]["sha"])
            assert (
                0 <= a["code_hits"] <= a["code"]["n"]
                and 0 <= a["subject_hits"] <= x["subject"]["n"]
            )
            later = a["diff"], a["added"], a["removed"], a["phrase"]
            assert re.fullmatch("[a-f0-9]{64}", a["phrase"])
            assert new.setdefault((x["id"], a["file"]), later) == later
        out = dict(
            project=q,
            separate=int(separate),
            id=r["id"],
            earlier=r["earlier"],
            rating=r["rating"],
            position=int(r["prior_position"]),
            adjusted=w["wider"]["adjusted"],
        )
        for k in (
            "original",
            "stable",
            "files",
            "raised",
            "new",
            "repeat",
            "git0",
            "git3",
            "git10",
        ):
            out[k] = int(r[k])
        assert out["raised"] == out["new"] + out["repeat"]
        for k in SOURCES:
            hits = [a[k + "_hits"] for a in x["files"]]
            assert max(hits or [0]) <= x[k + "_hits"] <= sum(hits)
            out[k + "_hits"] = x[k + "_hits"]
            out[k] = int(bool(x[k + "_hits"]))
            out["alert_" + k] = int(out["new"] or (out["repeat"] and out[k]))
            out["union_" + k] = int(out["git10"] or out["alert_" + k])
        yield out
    assert len(old) == 517


DIRECT = [
    "files",
    "new",
    "raised",
    "git0",
    "git3",
    "git10",
    "subject",
    "code",
    "alert_subject",
    "alert_code",
    "union_subject",
    "union_code",
]


def measures(rows):
    def jobs(group, keep):
        return len({v["id"] for v in group if keep(v)})

    added = [v for v in rows if not v["git10"]]
    rev = [v for v in rows if v["rating"] == "revise"]
    return dict(
        records=len(rows),
        jobs=jobs(rows, lambda v: True),
        revisions=len(rev),
        original=sum(v["original"] for v in rows),
        stable=sum(v["stable"] for v in rows),
        preserve=sum(v["rating"] == "preserve" for v in rows),
        revision_jobs=jobs(rev, lambda v: True),
        outside_git=len(added),
        revisions_outside_git=sum(v["rating"] == "revise" for v in added),
        original_outside_git=sum(v["original"] for v in added),
    )


def matched(rows, source):
    by_job = defaultdict(list)
    for v in rows:
        if v["raised"]:
            by_job[v["id"]].append(v)
    exact = []
    expectation = Counter()
    for job, candidates in by_job.items():
        repeat = [v for v in candidates if v["repeat"]]
        fresh = [v for v in candidates if v["new"]]
        n = sum(v[source] for v in repeat)
        exact.extend(fresh + sorted(repeat, key=lambda x: -x["position"])[:n])
        weight = n / len(repeat) if repeat else 0.0
        for k, v in measures(fresh).items():
            if k not in ("jobs", "revision_jobs"):
                expectation[k] += v
        for k, v in measures(repeat).items():
            if k not in ("jobs", "revision_jobs"):
                expectation[k] += v * weight
        nonrev = sum(v["rating"] != "revise" for v in repeat)
        pr = (
            1.0
            if any(v["rating"] == "revise" for v in fresh)
            else 1.0 - math.comb(nonrev, n) / math.comb(len(repeat), n)
        )
        expectation["revision_jobs"] += pr
        expectation["jobs"] += int(bool(fresh or n))
    return measures(exact), {k: round(v, 6) for k, v in expectation.items()}


def report(rows):
    result = {k: measures([v for v in rows if v[k]]) for k in DIRECT}
    result["all"] = measures(rows)
    result["other_paths"] = measures([v for v in rows if not v["files"]])
    for k in SOURCES:
        exact, uniform = matched(rows, k)
        for control in (exact, uniform):
            for key in ("jobs", "records"):
                assert control.get(key, 0) == result["alert_" + k][key]
        result["recent_" + k] = exact
        result["uniform_" + k] = uniform
    return result


def build(write):
    rows = list(process())
    assert len(rows) == 2118
    groups = {
        "all": rows,
        "separate": [v for v in rows if v["separate"]],
        "shared": [v for v in rows if not v["separate"]],
        "unadjusted": [v for v in rows if not v["adjusted"]],
    }
    projects = sorted(v["project"] for v in read(P / "accumulation.jsonl"))
    res = {k: report(g) for k, g in groups.items()}
    # 51 projects with readers, 48 with a prior writer, 41 with a review pair.
    assert len(projects) == 51 and len({v["project"] for v in rows}) == 41
    assert res["all"]["all"]["original"] == 64 and res["all"]["all"]["stable"] == 57
    assert res["all"]["raised"]["records"] == 1406 and res["all"]["raised"]["original"] == 55
    assert res["all"]["new"]["records"] == 50 and res["all"]["git10"]["original"] == 53
    assert res["all"]["all"]["revisions"] == 66
    omit = []
    for q in projects:
        keep = [v for v in rows if v["project"] != q]
        for method, c in report(keep).items():
            omit.append(dict(without=q, method=method, **c))
    emit(P / "repeat-pairs.csv", csv_text(rows), write)
    emit(P / "repeat-omit.csv", csv_text(omit), write)
    emit(P / "repeat-results.json", encode(res), write)
    for k in ("all", "separate"):
        print(k, res[k]["alert_subject"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    build(p.parse_args().write)
