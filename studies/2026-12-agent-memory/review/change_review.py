"""Check two review queues against the frozen calendar and all previous judgments."""

import argparse
import math
import statistics
from collections import Counter

if __package__:
    from .inspection import P, csv_text, emit, encode, key, read
else:
    from inspection import P, csv_text, emit, encode, key, read

METHODS = (
    "automatic",
    "files",
    "proposal",
    "proposed_raise",
    "raised",
    "unmarked",
    "new",
    "repeat",
    "read_or_review",
)


def expected(out):
    timeline = read(P.parent / "results/replay-stream.jsonl")
    opened = {q["id"]: q for q in timeline if q["role"] == "reader" and q["tree"] == "checked"}
    landed = {q["id"]: q for q in timeline if q["role"] == "writer" and q["tree"] == "checked"}
    earlier = {p["project"]: p for p in read(P / "accumulation.jsonl")}
    coded = {key(r): r for r in read(P / "inspection-pairs.csv") if r["calendar"] == "1"}
    assert len(coded) == 1924 and len(landed) == 952 and opened.keys() == landed.keys()
    assert len(earlier) == 51 and sorted(earlier) == [p["project"] for p in out]
    rows, errors = [], {}
    for d in out:
        name = d["project"]
        base = earlier[name]
        dates = {r["id"]: r for r in base["readers"]}
        writers = base["writers"]
        assert len(dates) == len(d["changes"])
        assert d["registered"] == [w["slot"] for w in writers if w["wider"]["written"]]
        for r in d["changes"]:
            task = r["id"]
            history = dates.pop(task)
            request, answer = opened.pop(task), landed.pop(task)
            assert answer["project"] == name and answer["commit"] == r["head"]
            assert request["project"] == name and request["commit"] == history["commit"]
            records = writers[: r["prior"]]
            assert history["index"] == len(records) == r["prior"]
            assert request["prior"] == [w["slot"] for w in records]
            valid = {w["slot"] for w in records if w["wider"]["written"]}
            available = r["tree"] == "checked"
            if not available:
                errors[task] = r["tree"]
                assert "confirmed" not in r
            else:
                for mode in ("confirmed", "proposed", "pending", "files"):
                    assert set(r[mode]) <= valid
                assert all(m["raised"] for m in r["confirmed"].values())
            received = {w for g in history["wider"]["probes"] for w in g["read"]}
            assert received <= valid
            for w in records:
                slot = w["slot"]
                note = coded.pop((task, w["id"]), None)
                was_read = slot in received
                assert was_read == (note is not None and note["automatic"] == "1")
                queue = r.get("proposed", {}).get(slot)
                alert = r.get("confirmed", {}).get(slot)
                prior = slot in r.get("pending", [])
                touched = any(
                    p.rsplit(":", 1)[0] in r.get("paths", []) for p in w["wider"]["registered"]
                )
                assert touched == (slot in r.get("files", []))
                for m in (queue, alert):
                    if m is not None:
                        assert slot in valid and 0 <= m["unresolved"] <= m["total"]
                        assert 0 < m["total"] <= len(w["wider"]["registered"])
                rows.append(
                    dict(
                        project=name,
                        id=task,
                        earlier=w["id"],
                        assessment=note["assessment"] if note else "unassessed",
                        checked=int(available),
                        saved=int(slot in valid),
                        automatic=int(was_read),
                        files=int(touched),
                        proposal=int(queue is not None),
                        proposed_raise=int(bool(queue and queue["raised"])),
                        raised=int(alert is not None),
                        pending=int(prior),
                        unmarked=int(bool(alert and not alert["unchanged"])),
                        new=int(bool(alert and not prior)),
                        repeat=int(bool(alert and prior)),
                        read_or_review=int(was_read or alert is not None),
                        unresolved=int(bool(alert and alert["unresolved"])),
                    )
                )
        assert not dates
    assert not coded and not landed and not opened
    assert len(rows) == 19398 and sum(r["automatic"] for r in rows) == 158
    return sorted(rows, key=key), errors


def report(rows, projects):
    groups = {i for t in projects for i in t}
    sizes = Counter(r["id"] for r in rows)
    loads = sorted(sizes[k] for k in groups)
    seen = Counter(r["earlier"] for r in rows)
    revisited = [r for r in rows if r["assessment"] == "revise"]
    return dict(
        records=len(rows),
        distinct=len(seen),
        returned_again=len(rows) - len(seen),
        jobs=len(sizes),
        sizes=Counter(loads),
        median=statistics.median(loads),
        p95=loads[math.ceil(0.95 * len(loads)) - 1],
        largest=max(loads),
        labels=Counter(r["assessment"] for r in rows),
        revision_jobs=len({r["id"] for r in revisited}),
        identities=len({r["earlier"] for r in revisited}),
        unresolved=sum(r["unresolved"] for r in rows),
        revision_unresolved=sum(r["unresolved"] for r in revisited),
        with_auto=sum(r["automatic"] for r in rows),
        unassessed_jobs=len({r["id"] for r in rows if r["assessment"] == "unassessed"}),
    )


def aggregate(out):
    rows, errors = expected(out)
    projects = {d["project"]: {r["id"] for r in d["changes"]} for d in out}
    assert sum(len(items) for items in projects.values()) == 952
    revisions = [r for r in rows if r["assessment"] == "revise"]
    assert len(revisions) == 64 and sum(r["assessment"] == "preserve" for r in rows) == 347
    detail, summary = [], {}
    for mode in METHODS:
        chosen = [r for r in rows if r[mode]]
        summary[mode] = report(chosen, projects.values())
        omitted = []
        for p, tasks in sorted(projects.items()):
            left = [r for r in revisions if r["project"] != p]
            omitted.append(sum(r[mode] for r in left) / len(left))
            here = report([r for r in chosen if r["project"] == p], [tasks])
            detail.append(
                dict(
                    method=mode,
                    project=p,
                    jobs=len(tasks),
                    queued=here["jobs"],
                    records=here["records"],
                    revise=here["labels"]["revise"],
                    preserve=here["labels"]["preserve"],
                    unassessed=here["labels"]["unassessed"],
                    revisions=sum(r["project"] == p for r in revisions),
                    omitted=omitted[-1],
                )
            )
        summary[mode]["omitted"] = [min(omitted), max(omitted)]
    result = dict(
        jobs=952,
        pairs=len(rows),
        missing=errors,
        record_counts=Counter(r["assessment"] for r in rows),
        revisions=report(revisions, projects.values()),
        lost=[list(key(r)) for r in revisions if not r["raised"]],
        unequal=sum(r["proposed_raise"] != r["raised"] for r in rows),
        opportunities=sum(r["saved"] for r in rows),
        pending=sum(r["pending"] for r in rows),
        unmarked_but_pending=sum(r["unmarked"] and r["repeat"] for r in rows),
        by_method=summary,
    )
    return rows, detail, result


def main(write=False):
    rows, details, summary = aggregate(read(P / "changes.jsonl"))
    emit(P / "changes-cases.csv", csv_text(rows), write)
    emit(P / "changes-projects.csv", csv_text(details), write)
    emit(P / "changes-results.json", encode(summary), write)
    print("Missing", len(summary["missing"]), "disagreements", summary["unequal"])
    for mode, r in summary["by_method"].items():
        print(mode, r["records"], r["jobs"], r["labels"]["revise"], r["labels"]["unassessed"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    main(parser.parse_args().write)
