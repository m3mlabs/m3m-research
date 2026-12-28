"""Recompute the main numbers in "What should an agent remember?" from the saved results.

Run from any folder with Python 3.12. It needs no packages, no model and no m3m.
"""

import csv
from pathlib import Path

PAPER = Path(__file__).resolve().parent / "paper"
failures = 0


def rows(name, **where):
    with (PAPER / name).open(newline="") as f:
        return [r for r in csv.DictReader(f) if all(r[k] == v for k, v in where.items())]


def count(found, field="resolved"):
    return sum(r[field] in ("1", "True") for r in found)


def check(label, expected, actual):
    global failures
    failures += expected != actual
    print("ok  " if expected == actual else "FAIL", label, actual, "" if expected == actual else f"expected {expected}")


def arms(label, name, expected, **where):
    for arm, (passed, total) in expected.items():
        found = rows(name, arm=arm, **where)
        check(f"{label}, {arm}", (passed, total), (count(found), len(found)))


def main():
    print("Missing information, correct exports")
    arms("every record available", "sessions.csv", {"archive": (128, 128), "current": (128, 128)}, lapse="0")
    arms("two rules' records gone", "sessions.csv", {"archive": (0, 64), "current": (55, 64)}, lapse="1")

    print("\nReal bugs, fixed out of those tried")
    arms("whole project, links to earlier changes", "field-repairs.csv", {"reset": (48, 59), "inherited": (49, 59)})
    arms("whole project, issue discussion", "unmarked-repairs.csv", {"absent": (84, 114)})
    arms("code only, earlier change", "strong-repairs.csv", {"archive": (117, 167), "summary": (117, 167)})
    arms("code only, issue discussion", "triage-repairs.csv", {"archive": (75, 114), "summary": (85, 114)})

    print("\nSaving, agents out of 64 that left every decision in m3m")
    for arm, expected in {"routine": 0, "responsible": 45}.items():
        found = rows("ownership-jobs.csv", arm=arm)
        check(arm, (expected, 64), (count(found, "full"), len(found)))

    print("\nDelivery, correct exports out of 64")
    arms("m3m alone", "continuity-sessions.csv", {"routine": (0, 64), "named": (48, 64)})
    arms("files, then files with m3m", "merge-sessions.csv", {"files": (49, 64), "both": (59, 64)})
    arms("same text in two places", "inline-sessions.csv", {"linked": (48, 64), "inline": (64, 64)})

    print("\nTrust, correct code")
    arms("Claude Opus", "ratify-opus-sessions.csv", {"proposed": (0, 192), "confirmed": (171, 192)})
    arms("Qwen4", "ratify-qwen-sessions.csv", {"proposed": (71, 192), "confirmed": (154, 192)})
    arms(
        "Qwen4 with a newer document",
        "supersession-sessions.csv",
        {"nov_proposed": (324, 512), "nov_confirmed": (270, 512)},
    )

    print("\nUpkeep, correct exports out of 64")
    for label, change, setting, expected in [
        ("edit, m3m with its flag", "edit", "flagged", 64),
        ("edit, m3m with no flag", "edit", "silent", 49),
        ("edit, markdown", "edit", "file", 64),
        ("new document, markdown", "document", "file", 23),
        ("new document, m3m", "document", "silent", 3),
        ("new document, markdown and an instruction", "document", "file_rule", 62),
        ("new document, m3m and an instruction", "document", "silent_rule", 53),
    ]:
        found = rows("freshness-main.csv", change=change, setting=setting)
        check(label, (expected, 64), (count(found, "correct"), len(found)))

    raise SystemExit(bool(failures))


if __name__ == "__main__":
    main()
