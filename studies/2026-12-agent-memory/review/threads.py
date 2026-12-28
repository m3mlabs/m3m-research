"""Check triage dispositions from source identifiers and join to grades only on request."""

import argparse
import collections
import csv
import hashlib
import io
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "paper"
ORDER = ["scope", "accepted", "transmit"]
YES = {"choice", "approach", "evidence"}
GROUPS = YES | {"repeat", "logistics", "unclear"}


def read(name):
    with (P / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def rows(name):
    return [
        json.loads(line)
        for line in (P / (name + ".jsonl")).read_text(encoding="utf-8").splitlines()
    ]


def labels(target):
    recorded = {}
    for f in sorted((P / "thread-audit").glob(target + "-*.tsv")):
        for v in f.read_text(encoding="utf-8").splitlines():
            i, *marks, reason = v.split("\t")
            i = int(i)
            assert (
                1 <= i <= 114 and i not in recorded and len(reason) >= 35 and reason.endswith(".")
            ), (target, i)
            recorded[i] = (*marks, reason)
    return recorded


def compile_rows(stage, partial):
    base = {r["id"]: r for r in read("note-review")}
    inputs = rows("thread-inputs")
    schedule = rows("triage")
    needed = ORDER[: ORDER.index(stage) + 1]
    scores = {t: labels(t) for t in needed}
    for k, s in scores.items():
        if k != stage or not partial:
            assert len(s) == 114, (k, len(s))
    accepted = rows("thread-accepted") if "accepted" in needed else []
    notes = rows("thread-notes") if "transmit" in needed else []
    assert len(inputs) == len(schedule) == 114
    assert not accepted or len(accepted) == 114
    assert not notes or len(notes) == 114
    out = []
    for i, (c, p) in enumerate(zip(schedule, inputs), 1):
        key = c["id"]
        req = base[key]
        assert p["number"] == i and p["id"] == key and p["thread"] == c["digest"]
        assert all(
            p[a] == req[b]
            for a, b in [("archive", "search_sha"), ("code", "code_sha"), ("request", "issue_sha")]
        )
        comments = p["comments"]
        assert [r["url"] for r in comments] == c["urls"]
        assert len(comments) == c["count"] and all(
            len(r["sha"]) == 64 and r["at"] < c["opened"] for r in comments
        )
        if i not in scores[stage]:
            continue
        cat, no, agreed, example, why = scores["scope"][i]
        n, flag = int(no), int(example)
        assert cat in GROUPS and 1 <= n <= len(comments) and 0 <= flag <= len(comments), i
        assert agreed in ("yes", "open", "na") and (agreed != "na") == (cat == "choice"), i
        if cat == "approach":
            assert flag, i
        row = dict(
            number=i,
            id=key,
            project=c["project"],
            class_=cat,
            target_ref=comments[n - 1]["url"],
            target_at=comments[n - 1]["at"],
            agreement=agreed,
            proposal=comments[flag - 1]["url"] if flag else "",
            point=why,
        )
        if accepted:
            ref = accepted[i - 1]
            assert (ref["number"], ref["id"]) == (i, key)
            for field in ["patch", "tests"]:
                assert len(ref[field]) == 64
            assert ref["patch"] == req["solution_sha"]
            assert ref["tests"] == req["tests_sha"]
            grade, num, reason = scores["accepted"][i]
            assert grade in {"required", "compatible", "conflicts", "uncertain", "na"}, i
            assert (cat in YES) == (grade != "na"), i
            num = int(num)
            assert 0 <= num <= len(ref["selectors"]) and (grade == "required") == bool(num), i
            row.update(
                check=grade, selector=ref["selectors"][num - 1] if num else "", check_reason=reason
            )
        if notes:
            ref = notes[i - 1]
            assert (ref["number"], ref["id"]) == (i, key)
            present, where, unsupported, reason = scores["transmit"][i]
            assert present in {"stated", "weakened", "reversed", "absent", "na"}, i
            assert (cat in YES) == (present != "na"), i
            assert unsupported in ("yes", "no", "unclear"), i
            where = int(where)
            assert 0 <= where <= len(comments), i
            if ref["skipped"]:
                assert ref["digest"] == hashlib.sha256(b"").hexdigest()
                assert present in {"na", "absent"} and not where and unsupported == "no"
            row.update(
                note=present,
                citation=comments[where - 1]["url"] if where else "",
                unsupported=unsupported,
                note_reason=reason,
                skipped=int(ref["skipped"]),
            )
        out.append(row)
    assert len(out) == len(scores[stage])
    return out


def audit(rows_):
    rowdata = read("triage-repairs")
    keyed = {(r["id"], r["arm"]): r for r in rowdata}
    writers = {r["id"]: r for r in read("triage-writers")}
    plus = {r["id"]: int(r["resolved"]) for r in read("strong-repairs") if r["arm"] == "archive"}
    assert len(keyed) == len(rowdata) == 342 and len(plus) == 167 and len(writers) == 114
    bodies = {r["id"]: r for r in rows("thread-notes")}
    tagged = []
    for q in rows_:
        k = q["id"]
        assert bodies[k]["digest"] == writers[k]["memo"] == keyed[k, "summary"]["note_input"]
        parts = {a: int(keyed[k, a]["resolved"]) for a in ["archive", "source", "summary"]}
        record = dict(**q, **parts, repeat_base=plus[k], changed=int(len(set(parts.values())) > 1))
        tagged.append(record)
    groups = {}
    for r in tagged:
        for label in [
            "all",
            "class/" + r["class_"],
            "check/" + r["check"],
            "proposal/" + str(int(bool(r["proposal"]))),
            "required_choice/" + str(int(r["check"] == "required" and r["class_"] == "choice")),
            "note/" + r["note"],
            "proposal_check/" + str(int(bool(r["proposal"]))) + "/" + r["check"],
        ]:
            count = groups.setdefault(label, collections.Counter())
            count.update(
                {s: r[s] for s in ["archive", "source", "summary", "repeat_base", "changed"]}
            )
            count["n"] += 1
            count["stated"] += int(r["note"] == "stated")
            count["unsupported"] += int(r["unsupported"] == "yes")
            count["cited"] += int(bool(r["citation"]))
            count["skipped"] += r["skipped"]
            count["grades/" + str(r["archive"]) + str(r["source"]) + str(r["summary"])] += 1
    return tagged, groups


def check(name, value, write):
    f = P / name
    if write and not f.exists():
        f.write_text(value, encoding="utf-8")
    assert f.read_text(encoding="utf-8") == value, name


def main(args):
    cases = compile_rows(args.stage, args.partial)
    print(len(cases), "cases")
    for k in ("class_", "agreement", "check", "note", "unsupported", "skipped"):
        print(k, dict(collections.Counter(r[k] for r in cases if k in r)))
    print("Proposals", sum(bool(q["proposal"]) for q in cases))
    if args.stage == "transmit" and not args.partial:
        if args.join:
            cases, groups = audit(cases)
            print(groups["all"])
            check(
                "thread-results.json",
                json.dumps(groups, sort_keys=True, indent=2) + "\n",
                args.write,
            )
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=list(cases[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(cases)
        check(
            "thread-effects.csv" if args.join else "thread-judgments.csv",
            out.getvalue(),
            args.write,
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=ORDER, default="transmit", nargs="?")
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--join", action="store_true")
    ap.add_argument("--write", action="store_true")
    main(ap.parse_args())
