"""Keep timed delivery, attempted memory writes and observed behavior separate."""

import csv
import io
import re

from .assess import added, annotated, events, keycode, require, timing
from .coverage import note


def source_edit(event):
    if event["error"]:
        return False
    cmd = event["command"]
    if event["name"] == "apply_patch":
        return bool(re.search(r"\*\*\* (?:Add|Update|Delete) File: (?:\./)?src/", cmd))
    if event["name"] in ("Edit", "Write"):
        return bool(re.search(r'"file_path":\s*"(?:\./)?src/', cmd))
    return bool(
        event["name"] == "Bash"
        and "src/_pytest/" in cmd
        and re.search(r"\.write_text\(|>\s*(?:\./)?src/|sed\s+-i|['\"]w['\"]\)", cmd)
    )


def progress(row):
    data = list(events(row))
    edit = next((e for e in data if source_edit(e)), None)
    delivery = next((e for e in data if e["auto"] or e["explicit"]), None)
    prior = None
    if not note(row["key"], row["arm"]):
        state = "background"
    elif not edit:
        state = "no source edit"
    elif timing(row)["opening_reason"]:
        state = "before"
    elif delivery is None:
        state = "unobserved"
    elif delivery["batch"] and delivery["batch"] == edit["batch"]:
        state = "same batch"
    elif delivery["number"] < edit["number"]:
        state = "before"
    else:
        state = "at edit or later"
    if delivery:
        prior = sum(
            e["searched"]
            and (not delivery["batch"] or delivery["batch"] != e["batch"])
            and e["number"] < delivery["number"]
            for e in data
        )
    return dict(
        first_edit=edit["number"] if edit else None,
        before_edit=state,
        first_return=delivery["number"] if delivery else None,
        on_search=delivery["searched"] and delivery["auto"] if delivery else None,
        prior_searches=prior,
    )


def build_row(row, grade):
    fields = (
        "phase",
        "repeat",
        "model",
        "key",
        "task",
        "arm",
        "order",
        "input",
        "cache_read",
        "cache_write",
        "output",
    )
    details = {k: row[k] for k in fields}
    tests = grade.get("tests") or {}
    extra = grade.get("compatibility", {})
    outcome = {
        "submitted": grade["submitted"],
        "request": grade.get("request", {}).get("ok"),
        "compatibility": extra.get("ok"),
        "setup": extra.get("setup"),
        "plain": extra.get("plain"),
        "fixture": grade.get("transfer", {}).get("ok"),
        "visits": " ".join(extra.get("events", [])),
        "functional": grade["ok"],
        "original": grade.get("original", {}).get("summary"),
        "own_with_patch": tests.get("good", {}).get("summary"),
        "own_with_defect": tests.get("bad", {}).get("summary"),
        "detects_defect": tests.get("useful"),
    }
    return dict(
        **details, id=keycode(row), **outcome, **timing(row), **progress(row), new=len(added(row))
    )


def table(rows, judgments, grades, build=False):
    stream = io.StringIO()
    writer = None
    for row in rows:
        if (row["task"] == "implement") != build:
            continue
        code = keycode(row)
        data = build_row(row, grades[code]) if build else annotated(row, judgments[code])
        if writer is None:
            writer = csv.DictWriter(stream, fieldnames=list(data), lineterminator="\n")
            writer.writeheader()
        writer.writerow(data)
    require(writer is not None, "No rows")
    return stream.getvalue()
