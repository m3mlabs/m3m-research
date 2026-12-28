"""Rebuild a table of source claims independently of patch outcomes."""

import argparse
import collections
import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "paper"
PARTS = dict(H="source", I="issue", C="code", S="search", P="solution", T="tests")
VOCAB = ("incremental", "open", "visible", "changed", "none")
TRACES = ("yes", "weak", "no")
SHA = dict(H="origin", I="issue_sha", C="code_sha", S="search_sha", P="solution_sha", T="tests_sha")


def sha(value):
    return hashlib.sha256(value.encode()).hexdigest()


def review_set():
    with (ROOT / "note-review.csv").open() as f:
        docs = sorted(csv.DictReader(f), key=lambda s: sha("opportunity|" + s["id"]))
    assert len(docs) == len({r["id"] for r in docs}) == 167
    return dict(enumerate(docs, 1))


def sources(job, work):
    record = json.loads((work / f"{int(job['num']):03}.json").read_text())
    assert job["id"] == record["id"]
    pieces = {}
    for part, name in PARTS.items():
        body = record[name]
        assert job[SHA[part]] == sha(body), (part, job["id"])
        pieces[part] = body.splitlines()
    return pieces


def rows(kind, jobs, work):
    collected = {}
    for path in sorted((ROOT / "opportunity").glob(kind + "-*.tsv")):
        for row in path.read_text().splitlines():
            pos, label, links, why = row.split("\t")
            i = int(pos)
            assert i not in collected and len(why) >= 35 and why.endswith("."), i
            assert i in jobs, i
            if kind == "point":
                assert label in VOCAB, i
                refs = links.split()
                assert all(re.fullmatch("[HICSPT][1-9][0-9]*", r) for r in refs), i
                where = {r[0] for r in refs}
                assert "H" in where and where.intersection("PT"), i
                assert label != "visible" or where.intersection("ICS"), i
                if work:
                    material = sources(jobs[i], work)
                    for ref in refs:
                        assert material[ref[0]][int(ref[1:]) - 1].strip(), (i, ref)
            else:
                assert label in TRACES and links == "-", i
                assert jobs[i]["support"] != "empty" or label == "no"
            collected[i] = label, links, why
    return collected


def cross(cases, a, b):
    return {
        group: dict(collections.Counter(r[b] for r in cases if r[a] == group))
        for group in sorted({r[a] for r in cases})
    }


def write_or_check(path, content, write):
    if write:
        path.write_text(content)
    else:
        assert path.read_text() == content, path.name


def summarize(out, write):
    import io

    handle = io.StringIO()
    table = csv.DictWriter(handle, fieldnames=list(out[0]), lineterminator="\n")
    table.writeheader()
    table.writerows(out)
    write_or_check(ROOT / "opportunity.csv", handle.getvalue(), write)
    findings = dict(
        source=dict(collections.Counter(r["point"] for r in out)),
        retention=cross(out, "point", "conveys"),
        support=cross(out, "point", "support"),
        previous=cross(out, "point", "transfer"),
        direct=cross(out, "direct", "point"),
        project=cross(out, "project", "point"),
        incremental=sum(r["point"] == "incremental" and r["conveys"] == "yes" for r in out),
        inclusive=sum(
            r["point"] in ("incremental", "open") and r["conveys"] in ("yes", "weak") for r in out
        ),
    )
    write_or_check(
        ROOT / "opportunity.json", json.dumps(findings, indent=2, sort_keys=True) + "\n", write
    )
    print(findings["source"], findings["retention"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "action", choices=["inspect", "convey", "progress", "audit"], nargs="?", default="audit"
    )
    p.add_argument("ids", type=int, nargs="*")
    p.add_argument("--write", action="store_true")
    p.add_argument("--work", type=Path)
    args = p.parse_args()
    jobs = review_set()
    points = rows("point", jobs, args.work)
    carried = rows("carry", jobs, None)
    eligible = {n for n in points if points[n][0] in VOCAB[:3]}
    assert set(carried) <= eligible
    if args.action == "progress":
        print("Point", len(points), "through", max(points, default=0), "carried", len(carried))
        if set(points) == set(jobs):
            print("Awaiting retention review", sorted(eligible - carried.keys()))
        return
    if args.action == "inspect":
        for i in args.ids:
            print(i, jobs[i]["id"])
            for part, doc in sources(jobs[i], args.work).items():
                for n, line in enumerate(doc, 1):
                    if line.strip():
                        print(part + str(n), line)
        return
    assert set(points) == set(jobs)
    messages = {
        m["id"]: m for m in map(json.loads, (ROOT / "handoff-text.jsonl").read_text().splitlines())
    }
    assert set(messages) == {j["id"] for j in jobs.values()}
    if args.action == "convey":
        for i in args.ids:
            assert i in eligible
            print(i, points[i][-1])
            print("Memo", " ".join(messages[jobs[i]["id"]]["text"].split()))
        return
    assert set(carried) == eligible
    out = []
    for i, job in jobs.items():
        assert sha(messages[job["id"]]["text"]) == job["note_sha"]
        label, links, why = points[i]
        passed, _, detail = carried.get(i, ("-", "-", ""))
        out.append(
            dict(
                number=i,
                id=job["id"],
                project=job["project"],
                direct=job["direct"],
                point=label,
                references=links,
                reason=why,
                conveys=passed,
                comment=detail,
                transfer=job["transfer"],
                support=job["support"],
            )
        )
    summarize(out, args.write)


if __name__ == "__main__":
    main()
