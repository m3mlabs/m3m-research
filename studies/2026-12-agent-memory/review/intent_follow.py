"""Link each follow-up judgment to dated public events and tabulate the two definitions."""

import argparse
import re
from collections import Counter

from intent import PAPER, YES, emit, match, reread, sample, sheets, sources
from ticket_paths import emit_table

FIELDS = (
    "batch",
    "point",
    "decision",
    "original",
    "outcome",
    "reference",
    "inspection",
    "missing",
    "impact",
    "revision",
    "explanation",
)
ADDRESSES = ("point", "original", "reference", *FIELDS[6:10])
REASON = frozenset("LPCO")
LABELS = YES | frozenset("DTBNAXU")


def read():
    rows = []
    last = 0
    for p in sorted((PAPER / "questions").glob("follow-*.tsv")):
        assert p.stem == f"follow-{last + 1:04d}"
        for j, line in enumerate(p.read_text(encoding="utf-8").splitlines()):
            parts = line.split("\t")
            assert len(parts) == len(FIELDS)
            r = dict(zip(FIELDS, parts))
            r["batch"] = k = int(r["batch"])
            assert k == last + 1 or (j and k == last)
            last = k
            assert len(r["explanation"]) >= 20 and r["explanation"].endswith(".")
            dec = r["decision"]
            assert dec in LABELS
            assert r["point"] != "-"
            if dec in YES:
                assert r["outcome"] in REASON | frozenset("EVZ")
                assert (r["outcome"] == "Z") == (r["reference"] == "-")
            else:
                assert r["outcome"] == "-" and r["original"] == "-"
                assert (dec == "D") == (r["reference"] != "-")
            rows.append(r)
    return rows


def cite(events, item, address):
    if address == "-":
        return None
    assert re.fullmatch(r"[1-9][0-9]*\.[1-9][0-9]*", address)
    i, j = map(int, address.split("."))
    source = events[i - 1]
    assert 1 <= j <= source["lines"] and source["task"] == item, (address, item)
    return source


def follow(tasks, events, panel, rows):
    possible = sorted((r for r in panel if r["possible"]), key=lambda x: x["event"])
    case_ids = sorted(set(r["task"] for r in possible))
    assert len(possible) == 555 and len(case_ids) == 408
    assert len(rows) == len(possible)
    required = {r["event"] for r in panel if r["required"]}
    retained = {x["point"] for x in rows if x["decision"] in YES}
    origins = set()
    output = []
    for x, record in zip(rows, possible):
        task = record["task"]
        assert case_ids[x["batch"] - 1] == task
        refs = {k: cite(events, task, x[k]) for k in ADDRESSES}
        trigger = refs["point"]
        assert trigger["event"] == record["event"], (x["point"], record["event"])
        q = refs["original"] or trigger
        a = refs["reference"]
        keep = x["decision"] in YES
        if x["decision"] == "D":
            assert x["reference"] in retained
        if keep:
            assert q["event"] <= trigger["event"]
            address = x["original"] if refs["original"] else x["point"]
            assert address not in origins, address
            origins.add(address)
        # With edited bodies, the version with the question can postdate its reply.
        elapsed = a["at"] - q["at"] if keep and a else ""
        links = {k + "_url": (v["url"] if v else "") for k, v in refs.items()}
        output.append(
            dict(
                task=task,
                project=tasks[task]["project"],
                **x,
                **links,
                screen=int(bool(record["matches"])),
                first=record["first"],
                second=record["second"],
                both=record["required"],
                broad=int(keep),
                primary=int(keep and q["event"] in required),
                question=address if keep else "",
                question_url=q["url"] if keep else "",
                question_kind=q["kind"] if keep else "",
                question_screen=int(bool(q["matches"])) if keep else "",
                answer_kind=a["kind"] if keep and a else "",
                same_event=int(q == a) if keep and a else "",
                signed_seconds=elapsed,
                partial=trigger["partial"],
            )
        )
    assert len(origins) == len(retained)
    return output


def sizes(rows):
    return dict(
        n=len(rows),
        tasks=len({r["task"] for r in rows}),
        projects=len({r["project"] for r in rows}),
    )


def replies(rows):
    return dict(
        **sizes(rows),
        request=Counter(r["decision"] for r in rows),
        outcome=Counter(r["outcome"] for r in rows),
        question_kind=Counter(r["question_kind"] for r in rows),
        answer_kind=Counter(r["answer_kind"] for r in rows if r["answer_kind"]),
        order=Counter(
            "same"
            if r["same_event"]
            else "other_earlier"
            if r["signed_seconds"] < 0
            else "other_later"
            if r["signed_seconds"] > 0
            else "other_tied"
            for r in rows
            if r["answer_kind"]
        ),
        markers={key: sum(r[key] != "-" for r in rows) for key in FIELDS[6:10]},
    )


def section(rows):
    return dict(
        all=replies(rows),
        report=replies([r for r in rows if r["outcome"] in REASON]),
        issue=replies([r for r in rows if r["question_kind"].startswith("issue")]),
        review=replies([r for r in rows if not r["question_kind"].startswith("issue")]),
        selected_control=replies([r for r in rows if not r["screen"]]),
        outside_screen=replies([r for r in rows if not r["question_screen"]]),
        earlier_point=replies([r for r in rows if r["original"] != "-"]),
        partial=replies([r for r in rows if r["partial"]]),
        with_impact=replies([r for r in rows if r["impact"] != "-"]),
        with_missing=replies([r for r in rows if r["missing"] != "-"]),
    )


def omissions(tasks, rows):
    groups = sorted({r["project"] for r in tasks.values()})
    out = []
    for k in ("primary", "broad"):
        for project in ["", *groups]:
            left = [r for r in rows if r[k] and r["project"] != project]
            frame = sum(x["project"] != project for x in tasks.values())
            reports = [r for r in left if r["outcome"] in REASON]
            size = sizes(left)
            out.append(
                dict(
                    rule=k,
                    without=project,
                    total_tasks=frame,
                    **size,
                    share_of_tasks=f"{size['tasks'] / frame:.6f}",
                    reports=len(reports),
                    report_tasks=sizes(reports)["tasks"],
                    reported_share=f"{len(reports) / len(left):.6f}",
                )
            )
    return out


def rechecks(rows, panel):
    both = [r for r in panel if "second" in r]
    return dict(
        reread_n=len(both),
        all=Counter(r["first"] + r["second"] for r in both),
        repeated_negatives=Counter(r["second"] for r in both if r["first"] == "N"),
        control=Counter(r["first"] + r.get("second", "-") for r in panel if not r["matches"]),
        candidates=sizes(rows),
        both=sizes([r for r in rows if r["both"]]),
        both_context=Counter(r["decision"] for r in rows if r["both"]),
        other_context=Counter(r["decision"] for r in rows if not r["both"]),
        lost_both=Counter(r["decision"] for r in rows if r["both"] and not r["primary"]),
        added_primary=Counter(r["decision"] for r in rows if not r["both"] and r["primary"]),
    )


def main(write):
    tasks, events = sources()
    first = sheets("first", sample(events))
    panel = match(first, sheets("second", reread(first)))
    rows = follow(tasks, events, panel, read())
    for r in rows:
        assert r["primary"] <= r["broad"]
    inspected = {r["task"] for r in rows}
    report = dict(
        frame=len(tasks),
        readings=rechecks(rows, panel),
        context_messages=sum(r["task"] in inspected for r in events),
        primary=section([r for r in rows if r["primary"]]),
        broad=section([r for r in rows if r["broad"]]),
    )
    emit_table("intent-follow", rows, write)
    emit_table("intent-omissions", omissions(tasks, rows), write)
    emit("results", report, write)
    print(report["readings"])
    for k in ["primary", "broad"]:
        print(k, report[k]["all"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
