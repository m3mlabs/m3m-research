"""Match expiring approval numbers across work sessions. All rates are descriptive."""

import argparse
import csv
import io
import json
import random
import re
from collections import Counter, defaultdict

from continuity import index
from filing import NAMES, material
from notice import history
from threads import check
from verify import records, rows
from writers import FRAME

ID = re.compile(r"(?<![A-Za-z0-9])[JF]\d{4}-\d+(?![A-Za-z0-9])")
RECEIPTS = {"initial", "read", "search", "read_hook", "search_hook", "explicit"}
INPUTS = {"request", "edit"}


def markers(assignment):
    rng = random.Random(assignment["seed"] + 110921)
    rng.sample(NAMES, 62)
    rng.sample(range(10000, 99000), 31)
    ai = rng.randrange(31)
    for j, level in enumerate(assignment["levels"]):
        if level != "handover":
            continue
        for v, prefix in enumerate("JF"):
            draw = random.Random(assignment["seed"] * 817 + ai * 101 + j * 3 + v)
            yield j, v, f"{prefix}{draw.randrange(2000, 9999)}-{ai * 6 + j + 10}"


def validate(row, notice, truth):
    assert row["cutoff"] == notice["limit"]
    limit = row["cutoff"] or float("inf")
    expected = {t for _, _, t in truth}
    assert len(truth) == len(expected) == 4
    assert row["numbers"] == [t for _, _, t in truth]
    assert row["upstream"] == sorted(t for _, v, t in truth if v == 1)
    assert row["events"] == sorted(row["events"])
    for k in ("answer", "program"):
        assert row[k] == sorted(expected.intersection(row[k]))
    starts = {e["start"] for e in notice["returns"] + notice["no_hook"]}
    for time, step, route, found in row["events"]:
        assert found and found == sorted(expected.intersection(found))
        if route == "initial":
            assert time == step == 0
        elif route in INPUTS:
            assert step == 0 and 0 < time <= limit
            assert time in starts
            if route == "edit":
                assert time == limit
        else:
            call = notice["returns"][step - 1]
            assert step > 0 and 0 < time == call["end"] < limit
            assert route in RECEIPTS | {"failure"}
            assert (route == "failure") == call["failed"]
            if route == "explicit":
                assert call["manual"]
            if route in {"read", "search"}:
                assert not call["manual"]


def exposure(row, ref, note, file):
    events = [(t, r) for t, _, r, codes in row["events"] if ref in codes]
    read = [t for t, r in events if r in RECEIPTS]
    acts = [t for t, r in events if r in INPUTS]
    kinds = {r for _, r in events}
    emitted = bool(acts or ref in row["answer"] or ref in row["program"])
    return dict(
        note=ref in note,
        file=ref in file,
        stored=ref in note or ref in file,
        initial="initial" in kinds,
        explicit="explicit" in kinds,
        hook_read="read_hook" in kinds,
        hook_search="search_hook" in kinds,
        ordinary=bool(kinds & {"read", "search"}),
        failure="failure" in kinds,
        recorded=bool(read),
        request="request" in kinds,
        edit="edit" in kinds,
        acted=bool(acts),
        after=bool(acts and read and min(acts) > min(read)),
        program=ref in row["program"],
        answer=ref in row["answer"],
        emitted=emitted,
        without_record=emitted and not read,
        untraced=emitted and ref not in note and ref not in file,
    )


def flags(d, panel, f):
    if panel == "continuity":
        clean = int(f["clean"])
        document = 0
    else:
        clean = int(f["memory"]) * int(f["store_current"])
        document = int(f["document"])
    assert f["correct"] == d["correct"] and f["revised"] == d["revised"]
    return dict(
        entire=bool(document or clean),
        complete_note=clean,
        complete_file=document,
        revised=int(d["revised"]),
        correct=int(d["correct"]),
        outdated=d["revised"] == "1" and d["observed"] == d["old"],
    )


def audit(panel):
    files, _ = material()
    claims = index(records("ownership-claims"))
    workers = index(rows("ownership-writers"))
    sessions = index(rows(panel + "-sessions"))
    answers = index(rows(panel + "-answers"))
    decisions = index(rows(panel + "-decisions"), "order")
    fields = index(rows(panel + "-fields"), "field")
    notices = index(records(panel + "-notice"))
    logs = index(records(panel + "-identifiers"))
    assert sessions.keys() == notices.keys() == answers.keys() == logs.keys()
    gates = index(rows("continuity-gates")) if panel == "continuity" else {}
    for (k, a), row in logs.items():
        s, notice, reply = sessions[k, a], notices[k, a], answers[k, a]
        assert s["session_hash"] == row["session_hash"] == reply["session_hash"]
        assert row["message_hash"] == reply["message_hash"]
        assert s["seal"] == row["seal"]
        writer = a if panel == "continuity" else "responsible"
        assert s["writer"] == row["writer"] == workers[k, writer]["session_hash"]
        truth = list(markers(FRAME[k]))
        history(s, notice)
        validate(row, notice, truth)
        named = files[k, s["start"], writer] if panel == "merge" else {}
        notes = [] if a == "files" else claims[k, writer]["claims"]
        # Scan original strings. JSON escapes attach a letter n to an ID at
        # column one and destroy the left boundary.
        note = {
            token
            for m in notes
            if m["action"] != "removed"
            for text in [m["reason"], *(e["path"] for e in m["sites"])]
            for token in ID.findall(text)
        }
        plain = {
            token
            for p, v in named.items()
            for text in (p, v["reason"])
            for token in ID.findall(text)
        }
        if gates:
            gate = gates[k, a]
            passed = all(int(gate[t]) for t in ("preview", "wire", "repeat_preview", "repeat_wire"))
            state = "accepted" if passed else "blocked"
        else:
            state = "unresolved"
        if int(s["resolved"]):
            state = "solved"
        for j, v, ref in truth:
            d, f = decisions[k, a, j], fields[k, a, j]
            assert d["expired"] == f["expired"] == "1"
            met = exposure(row, ref, note, plain)
            met.update(flags(d, panel, f))
            yield dict(
                id=k,
                arm=a,
                start=s["start"],
                files=int(bool(named)),
                state=state,
                field=j,
                name=f["name"],
                version="oct" if v else "jul",
                ref=ref,
                **{n: int(x) for n, x in met.items()},
            )


def tabulate(entries):
    totals = defaultdict(Counter)
    jobs = defaultdict(list)
    for r in entries:
        numbers = {k: v for k, v in r.items() if isinstance(v, int) and k not in ("files", "field")}
        for group in [
            "all",
            r["start"],
            r["state"],
            "changed" if r["revised"] else "repeated",
            "whole" if r["entire"] else "incomplete",
            "file" if r["files"] else "no_file",
        ]:
            tally = totals["/".join([r["arm"], r["version"], group])]
            tally.update(numbers)
            tally["n"] += 1
        jobs[r["id"], r["arm"], r["version"]].append(r)
    sessions = defaultdict(Counter)
    for (_, arm, version), cells in jobs.items():
        assert len(cells) == 2 and sum(x["revised"] for x in cells) == 1
        old = int(any(x["outdated"] for x in cells))
        state = cells[0]["state"]
        for group in ("all", state, cells[0]["start"], "file" if cells[0]["files"] else "no_file"):
            tally = sessions["/".join([arm, version, group])]
            tally["n"] += 1
            tally["outdated"] += old
            for k in (
                "stored",
                "recorded",
                "entire",
                "acted",
                "after",
                "program",
                "answer",
                "emitted",
                "correct",
            ):
                total = sum(x[k] for x in cells)
                tally[k + str(total)] += 1
                tally[k + "_any"] += int(total > 0)
    return dict(fields=totals, sessions=sessions)


def main(panel, write):
    output = list(audit(panel))
    assert len(output) % 4 == 0 and len(output) <= 512
    summary = tabulate(output)
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(output[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(output)
    check(panel + "-marker-fields.csv", f.getvalue(), write)
    check(panel + "-markers.json", json.dumps(summary, indent=2, sort_keys=True) + "\n", write)
    for key, v in sorted(summary["fields"].items()):
        if key.endswith("/all"):
            print(
                key,
                {
                    k: v[k]
                    for k in (
                        "n",
                        "stored",
                        "recorded",
                        "acted",
                        "after",
                        "program",
                        "answer",
                        "emitted",
                        "untraced",
                    )
                },
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only", choices=["continuity", "merge"])
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    for panel in [args.only] if args.only else ["continuity", "merge"]:
        main(panel, args.write)
