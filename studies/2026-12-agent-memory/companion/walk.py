"""A reduced, tool-side sequence for each pair of store transfers."""

import csv
import json
from collections import defaultdict
from pathlib import Path


def assemble(rec, delivered, fields, labels):
    marks = defaultdict(set)
    for i, ds in enumerate(delivered["routes"]):
        for e in ds:
            if e["route"] in ("prompt", "read", "search"):
                marks[e["step"]].add((i, "archive", e["version"], e["route"]))
    for e in delivered["natural"]:
        assert 1 <= e["step"] <= len(rec["returns"])
        for j in range(6):
            r = fields[j]
            for col, which in [("current_keys", 1), ("obsolete_keys", 0)]:
                if e["key"] in r[col].split("|"):
                    marks[e["step"]].add((j, "store", which, e["route"]))
    for e in delivered.get("evidence", []):
        for file in e["whole"]:
            for j, grade in enumerate(labels[file]):
                if grade == "C":
                    marks[e["step"]].add((j, "file", 1, e["route"]))
    cutoff = rec["limit"] or float("inf")
    result = [dict(step=0, when=0, tool="Prompt", early=True, evidence=sorted(marks.pop(0, ())))]
    first = next(
        (
            q["end"]
            for q in rec["returns"]
            if q["path"] and q["suggestion"] and not q["failed"] and q["end"] < cutoff
        ),
        None,
    )
    for q in rec["returns"] + rec["no_hook"]:
        time = q.get("end", q["start"])
        i = q.get("step")
        facts = sorted(marks.pop(i, ()))
        flags = [
            k
            for k in (
                "lookup",
                "manual",
                "path",
                "specific",
                "suggestion",
                "count",
                "skipped",
                "denied",
                "failed",
                "clip",
                "filtered",
            )
            if q.get(k)
        ]
        if not (facts or flags):
            continue
        if not i:
            flags.append("absent")
        if first and first < q["start"] < cutoff:
            flags.append("after")
        if first and q["start"] and q["start"] <= first < time < cutoff:
            flags.append("pending")
        result.append(
            dict(
                step=i,
                when=time,
                tool=q["tool"],
                early=bool(0 < time < cutoff),
                evidence=facts,
                flags=flags,
            )
        )
    assert not marks
    result.append(
        dict(
            step=None,
            when=rec["limit"] or 100000,
            tool="Edit" if rec["limit"] else "End",
            early=False,
            evidence=[],
            boundary=True,
        )
    )
    return sorted(
        result,
        key=lambda r: (
            r["when"] or (0 if r["step"] == 0 else 200000),
            not r.get("boundary", False),
        ),
    )


def sample(truth, job, field, replies):
    case = truth["records"][job["id"]]
    spec = truth["fields"][job["domain"]][field]
    assert len(case) == len(replies) > 0
    for n, row in enumerate(case):
        source = row[spec["source"]]
        index = spec["inputs"].index(source)
        answers = [ar[index] for ar in spec["results"]]
        if answers[0] != answers[1]:
            bit = job["bits"][field]
            obs = replies[n]
            return dict(
                index=n + 1,
                source=spec["source"],
                input=json.dumps(source),
                expected=json.dumps(answers[bit]),
                observed=(
                    json.dumps(obs["wire"][spec["key"]]) if obs.get("exact") else "No valid record"
                ),
            )
    raise ValueError("The two policies have no distinguishing observation")


def trial_edits(jobs, lines, read):
    with (Path(__file__).resolve().parents[1] / "paper" / "unused-readings.tsv").open(
        encoding="utf-8"
    ) as f:
        readings = {r["id"]: r for r in csv.DictReader(f, delimiter="\t")}
    for record in read("unused-obstacles"):
        k = record["id"]
        assert int(record["result"] == "solved") == int(jobs[k]["named"]["reader"]["solved"])
        assert (k in readings) == (record["group"] == "cited" and record["result"] != "solved")
        jobs[k]["gap"] = record["group"]
        if k in readings:
            jobs[k]["trial"] = dict(reading=readings[k], tests={})

    def key(r):
        return r["id"], r["mode"]

    marks = {key(r): r for r in read("unused-verdicts")}
    edits = {key(r): r for r in lines("unused-edits")}
    keys = {}
    for r in lines("unused-trials"):
        job, mode = key(r)
        mark = marks.pop(key(r))
        draft = edits.pop(key(r))
        assert draft["program"] == r["program"] and r["stable"] and mark["stable"] == "1"
        trial = jobs[job]["trial"]
        if mode == "original":
            keys[job] = r["truth"]
        count = 0
        for observed, truth in zip(r["first"]["observations"], keys[job], strict=True):
            if (
                observed.get("exact")
                and not observed["mutation"]
                and set(observed["wire"]) == set(truth)
            ):
                count += int(
                    all(
                        type(observed["wire"][k]) is type(v) and observed["wire"][k] == v
                        for k, v in truth.items()
                    )
                )
        assert len(keys[job]) == 72 and (count == 72) == bool(int(mark["all_tests"]))
        trial["tests"][mode] = dict(
            count=count, public=int(mark["public"]), changes=draft["changes"]
        )
    assert not marks and not edits and len(keys) == 11
    for r in read("account-references"):
        if r["judgment"]:
            jobs[r["id"]].setdefault("references", []).append(
                {k: r[k] for k in ("arm", "reference", "field", "owner", "judgment")}
            )


def attach(jobs, lines, read, contents, panels=("continuity", "merge")):
    truth = contents("behavior-key")
    plan = {r["id"]: r for r in contents("schedule")["assignments"]}
    labels = {r["key"]: r["mask"] for r in read("filing-labels")}
    trial_edits(jobs, lines, read)
    fields = {(x["id"], x["arm"], int(x["field"])): x for x in read("ownership-fields")}
    for panel in panels:
        probes = {(r["id"], r["arm"]): r["observations"] for r in lines(panel + "-observations")}
        markers = defaultdict(list)
        for r in read(panel + "-marker-fields"):
            markers[r["id"], r["arm"], int(r["field"])].append(
                dict(
                    ref=r["ref"],
                    places=[
                        k
                        for k in (
                            "note",
                            "file",
                            "initial",
                            "ordinary",
                            "explicit",
                            "hook_search",
                            "hook_read",
                            "failure",
                            "request",
                            "edit",
                            "program",
                            "answer",
                        )
                        if r[k] == "1"
                    ],
                )
            )
        received = {(r["id"], r["arm"]): r for r in lines(panel + "-delivery")}
        answers = {(r["id"], r["arm"]): r for r in read(panel + "-answers")}
        for x in lines(panel + "-notice"):
            k, a = x["id"], x["arm"]
            reader = jobs[k][a]["reader"]
            writer = a if panel == "continuity" else "responsible"
            ans = answers.pop((k, a))
            assert reader["trace"] == x["session_hash"] == ans["session_hash"]
            if "disclosure" in reader:
                assert reader["disclosure"] == ans["category"]
            reader["disclosure"] = ans["category"]
            receipt = received.pop((k, a))
            reader["timeline"] = assemble(
                x, receipt, [fields[k, writer, j] for j in range(6)], labels
            )
            for j, v in enumerate(reader["fields"]):
                v["sample"] = sample(truth, plan[k], j, probes[k, a])
                v["numbers"] = markers.pop((k, a, j), [])
                assert len(v["numbers"]) == 2 * (plan[k]["levels"][j] == "handover")
                seen = [
                    (e[1], e[2], e[3])
                    for m in reader["timeline"]
                    if m["early"]
                    for e in m["evidence"]
                    if e[0] == j
                ]
                save = {route for source, version, route in seen if source == "store" and version}
                old = {
                    route for source, version, route in seen if source == "store" and not version
                }
                own = jobs[k][a]["fields"][j] if panel == "continuity" else v
                assert save == set(own["routes"].split("|")) - {""}
                assert old == set(own["old"].split("|")) - {""}
                if panel == "merge":
                    assert bool(v["file"]) == any(t == "file" for t, _, _ in seen)
        assert not answers and not received and not markers
