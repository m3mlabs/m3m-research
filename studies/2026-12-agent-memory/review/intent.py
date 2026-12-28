"""Check the event frame, sampling, annotation sequence and cited replies."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

if __package__:
    from .intent_frame import WORDS, ranges, reread, sample
else:
    from intent_frame import WORDS, ranges, reread, sample

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
KINDS = ("issue", "issue_comment", "pr", "pr_comment", "review", "inline")
YES = frozenset("RIM")


def sources():
    with (ROOT / "results/replay.csv").open(encoding="utf-8") as f:
        tasks = {x["id"]: x for x in csv.DictReader(f)}
    with (PAPER / "intent-frame.jsonl").open(encoding="utf-8") as f:
        events = list(map(json.loads, f))
    assert len(tasks) == 2902 and len(events) == 33434
    assert len(set(x["project"] for x in tasks.values())) == 72
    assert len({e["url"] for e in events}) == len(events)
    grouped = defaultdict(list)
    for i, event in enumerate(events, 1):
        task = event["task"]
        item = tasks[task]
        grouped[task].append(event)
        kind = event["kind"]
        parent = item["issue"] if kind.startswith("issue") else item["pr"]
        assert event["event"] == i and kind in KINDS
        assert re.fullmatch(r"https://github.com/[\w.-]+/[\w.-]+/(issues|pull)/[0-9]+", parent)
        assert event["url"].startswith(parent) and (event["url"] == parent) == (
            kind in ("issue", "pr")
        )
        assert re.fullmatch(r"[/#\w.-]*", event["url"][len(parent) :])
        assert event["partial"] == int(item["partial"])
        assert (
            event["at"]
            <= event["cut"]
            == int(datetime.fromisoformat(item["integrated"]).timestamp())
        )
        assert 0 < event["lines"] <= event["chars"] + 1
        for k in ("raw", "view", "scrubbed"):
            assert re.fullmatch("[0-9a-f]{64}", event[k])
        w = ranges(event["matches"], event["chars"])
        assert event["clip"] == int(w != [[0, event["chars"]]])
    assert set(grouped) == set(tasks)
    for seq in grouped.values():
        assert sum(e["kind"] == "issue" for e in seq) == 1
        assert sorted(seq, key=lambda row: (row["at"], row["url"])) == seq
    return tasks, events


def count(tasks, batch):
    return dict(
        messages=len(batch),
        assignments=len({r["task"] for r in batch}),
        projects=len({tasks[r["task"]]["project"] for r in batch}),
        partial=sum(r["partial"] for r in batch),
        clipped=sum(r["clip"] for r in batch),
        by_kind=Counter(r["kind"] for r in batch),
        words=Counter(WORDS[ix] for r in batch for _, _, ix in r["matches"]),
    )


def sheets(stage, panel):
    positions = []
    for path in sorted((PAPER / "questions").glob(stage + "-*.tsv")):
        assert path.stem == f"{stage}-{len(positions) + 1:04d}"
        for line in path.read_text(encoding="utf-8").splitlines():
            index, grade, ref, reason = line.split("\t")
            assert len(positions) + 1 == int(index) and grade in ("N", "M", "I", "R", "U")
            r = panel[int(index) - 1]
            if grade != "N" or stage == "second":
                assert 1 <= int(ref) <= r["lines"] and len(reason) >= 13 and reason.endswith(".")
            else:
                assert ref == "0" and reason == "-"
            positions.append(
                dict(
                    r,
                    **{
                        stage: grade,
                        stage + "_line": int(ref),
                        stage + "_reason": reason,
                        stage + "_n": int(index),
                    },
                )
            )
    assert len(positions) == len(panel), (len(positions), len(panel))
    return positions


def match(first, second):
    both = {r["url"]: r for r in second}
    assert len(both) == len(second)
    out = []
    for r in first:
        joint = both.pop(r["url"], r)
        a = joint["first"]
        b = joint.get("second", "")
        assert b or a == "N"
        out.append(
            dict(
                joint,
                required=int(a in YES and b in YES),
                possible=int(a != "N" or b not in ("", "N")),
            )
        )
    assert not both
    return out


def summary(tasks, events):
    chosen = sample(events)
    selected = [r for r in events if r["matches"]]
    reports = dict(
        population=count(tasks, events),
        screen=count(tasks, selected),
        control=count(tasks, [r for r in chosen if not r["matches"]]),
        assessed=count(tasks, chosen),
    )
    assert len(chosen) == min(len(selected), 3072) + 512
    return reports


def emit(name, report, write):
    from threads import check

    check("intent-" + name + ".json", json.dumps(report, sort_keys=True, indent=2) + "\n", write)


def main(args):
    tasks, events = sources()
    report = summary(tasks, events)
    print(
        {
            k: [v[d] for d in ("messages", "assignments", "projects", "clipped")]
            for k, v in report.items()
        }
    )
    emit("sample", report, args.write)
    if args.frame:
        return
    first = sheets("first", sample(events))
    if args.first:
        return
    second = sheets("second", reread(first))
    panel = match(first, second)
    print(len(first), len(second), sum(r["possible"] for r in panel))
    from ticket_paths import emit_table

    compact = [
        {k: v for k, v in r.items() if k not in ("matches", "scrubbed", "view", "raw")}
        for r in panel
    ]
    for r in compact:
        for key in ("second", "second_n", "second_line", "second_reason"):
            r.setdefault(key, "")
    emit_table("intent-readings", compact, args.write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--frame", action="store_true")
    p.add_argument("--first", action="store_true")
    main(p.parse_args())
