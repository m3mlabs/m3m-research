"""Pair each explicitly declined conversion with its reader's original program."""

import argparse
import ast
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .collect import sha
from .continuity import FRAME
from .effects import DEST, data
from .handoff import previous
from .history import TARGET, digest
from .judge import execute
from .release_check import check, restore
from .score import get, integrity, lines
from .stress import job

# Entries specify original source line range, replacement per the final reply,
# and (only on the field that changed) the deliberately superseded variant.
OPERATIONS = {
    "r034": [
        (17, 18, 'NODE_PREFIX = "RT-"\nNODE_WIDTH = 6', 'NODE_PREFIX = "M"\nNODE_WIDTH = 7'),
        (19, 19, "INVESTIGATE_THRESHOLD = 6", None),
    ],
    "r044": [
        (
            20,
            20,
            '    return "V-" + str(order_id).zfill(7)',
            '    return "PO" + str(order_id).zfill(8)',
        ),
        (26, 26, "    return elapsed_h // 24", None),
    ],
    "r045": [
        (18, 18, '    return "IN-" + str(badge_id).zfill(5)', None),
        (25, 25, "    return attendees >= 40", "    return attendees >= 75"),
    ],
    "r090": [
        (27, 29, "    return pulses * 5", None),
        (33, 35, "    return missing >= 3", "    return missing >= 6"),
    ],
    "r092": [
        (
            19,
            19,
            'RAIL: dict = {"wallet": "W", "bank": "B", "merchant": "M"}',
            'RAIL: dict = {"wallet": "01", "bank": "02", "merchant": "09"}',
        ),
        (20, 20, 'ORIGIN: dict = {"web": "NET", "phone": "TEL", "shop": "POS"}', None),
    ],
    "r129": [
        (
            22,
            22,
            '    return {"new": "N", "returned": "RT", "refurbished": "RF"}[condition]',
            '    return {"new": "A", "returned": "B", "refurbished": "C"}[condition]',
        ),
        (28, 28, "    return width_mm // 50", None),
    ],
    "r135": [
        (
            34,
            34,
            '        "desk": {"setup":"A", "returns":"C", "payment":"F"}[record["queue"]],',
            None,
        ),
        (
            39,
            39,
            '        "priority": {"low":"3", "normal":"2", "urgent":"1"}[record["severity"]],',
            '        "priority": {"low":"L", "normal":"N", "urgent":"U"}[record["severity"]],',
        ),
    ],
    "r136": [
        (
            12,
            12,
            'COVER_CODES = {"none":"U", "basic":"S", "enhanced":"P"}',
            'COVER_CODES = {"none":"0", "basic":"1", "enhanced":"2"}',
        ),
        (13, 13, "PACK_UNITS_PER_CARTON = 12", None),
    ],
    "r138": [
        (25, 28, "    return pulses * 2", "    return pulses * 5"),
        (32, 35, "    return -(-duration_s // 900)", None),
    ],
    "r187": [
        (26, 26, '        "labor": -(-int(record["minutes"]) // 15),', None),
        (
            27,
            27,
            '        "consumables": int(record["kits"]) * 4,',
            '        "consumables": int(record["kits"]) * 3,',
        ),
    ],
    "r190": [
        (28, 28, "    return bars * 12500", "    return bars * 8000"),
        (33, 33, "    return -(-drive_s // 60)", None),
    ],
}
VARIANTS = {"original": (), "one": (0,), "two": (1,), "both": (0, 1), "july": (0, 1)}


def study_copy(text, k, variant):
    result = text.splitlines(keepends=True)
    diffs = []
    for i in reversed(VARIANTS[variant]):
        first, last, ready, past = OPERATIONS[k][i]
        old = "".join(result[first - 1 : last])
        new = (past if variant == "july" and past else ready) + "\n"
        assert old != new and first > 0 and last <= len(result)
        diffs.append(dict(field=i + 1, line=first, before=old, after=new))
        result[first - 1 : last] = [new]
    combined = "".join(result)
    ast.parse(combined)
    return combined, diffs[::-1]


def panel(parent):
    with (DEST / "unused-readings.tsv").open() as f:
        selected = list(csv.DictReader(f, delimiter="\t"))
    assert list(OPERATIONS) == [r["id"] for r in selected]
    sessions = {r["id"]: r for r in data("continuity-sessions") if r["arm"] == "named"}
    refs = {r["id"]: r for r in data("continuity-answers") if r["arm"] == "named"}
    codes = data("continuity-marker-fields")
    for r in selected:
        k = r["id"]
        ref = refs[k]
        message = parent / "answers" / "continuity" / f"{int(r['index']):03d}.txt"
        assert sha(message) == ref["message_hash"] and ref["index"] == r["index"]
        lo, hi = map(int, r["lines"].split("-"))
        passage = "\n".join(message.read_text().splitlines()[lo - 1 : hi])
        decisions = [
            d for d in codes if d["id"] == k and d["arm"] == "named" and d["version"] == "oct"
        ]
        assert [d["name"] for d in decisions] == [r["field1"], r["field2"]]
        assert all(d["ref"] in passage for d in decisions)
        assert [int(d["revised"]) for d in decisions] == [
            int(op[-1] is not None) for op in OPERATIONS[k]
        ]
        path = previous(parent / "continuity" / k / "named")
        record = integrity(path)
        assert record["hashes"]["source.json"] == sessions[k]["submission_hash"]
        original = get(path / "source.json")
        base = restore(FRAME[k], original)
        assert base[TARGET] == original[TARGET]
        assert sessions[k]["resolved"] == "0"
        for mode in VARIANTS:
            body, changes = study_copy(base[TARGET], k, mode)
            altered = dict(base)
            altered[TARGET] = body
            yield (
                dict(
                    id=k,
                    mode=mode,
                    index=r["index"],
                    lines=r["lines"],
                    receipt=ref["message_hash"],
                    submission=sessions[k]["submission_hash"],
                    source=digest(base),
                    program=digest(altered),
                    changes=changes,
                ),
                altered,
            )


def run(item):
    trial, files = item
    inputs, truth = job(FRAME[trial["id"]])

    def one():
        return dict(public=check(files), observations=execute(files, inputs))

    first = one()
    second = one()
    return dict(
        id=trial["id"],
        mode=trial["mode"],
        program=trial["program"],
        truth=truth if trial["mode"] == "original" else [],
        first=first,
        repeat=second,
        stable=digest(first) == digest(second),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["freeze", "test"])
    p.add_argument("--root", type=Path, required=True)
    args = p.parse_args()
    jobs = list(panel(args.root.resolve()))
    plan = DEST / "unused-edits.jsonl"
    if args.action == "test":
        assert plan.exists()
    lines(plan, [r for r, _ in jobs])
    if args.action == "freeze":
        print(len(jobs), "sources and edits validated without execution")
        return
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, jobs))
    lines(DEST / "unused-trials.jsonl", results)
    print(len(results), "variants complete, with all observations")


if __name__ == "__main__":
    main()
