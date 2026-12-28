"""Recompute the main numbers in "What the agent didn't read" from the saved results.

Run from any folder with Python 3.12. It needs no packages, no model and no m3m.
"""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
failures = 0


def check(label, expected, actual):
    global failures
    failures += expected != actual
    print("ok  " if expected == actual else "FAIL", label, actual, "" if expected == actual else f"expected {expected}")


def share(part, whole):
    return round(100 * part / whole)


def lines(name):
    return [json.loads(line) for line in (DATA / name).read_text().splitlines()]


def notes():
    with (DATA / "notes.csv").open(newline="") as f:
        every = list(csv.DictReader(f))
    checked = [n for n in every if n["result"] != "not checked"]
    changed = Counter(n["run"] for n in checked if n["result"] != "confirmed")
    size = Counter(n["run"] for n in checked)
    result = Counter(n["result"] for n in checked)
    corrected = result["corrected"] + result["lines changed"]

    print("What a second agent did with each note")
    check("checked", 1190, len(checked))
    check("never checked", 281, len(every) - len(checked))
    check("confirmed as written", (872, 73), (result["confirmed"], share(result["confirmed"], len(checked))))
    check("corrected", (294, 25), (corrected, share(corrected, len(checked))))
    check("only the cited lines changed", 9, result["lines changed"])
    check("dropped", (24, 2), (result["dropped"], share(result["dropped"], len(checked))))
    shares = [share(changed[run], size[run]) for run in size]
    check("runs", 9, len(size))
    check("lowest and highest share changed in a run", (14, 43), (min(shares), max(shares)))
    check("checks by Claude Sonnet", 1050, sum("sonnet" in n["checker"] for n in checked))

    print("\nNotes that say only, every or never")
    for label, value, expected in (("with one of the words", "1", (586, 23)), ("without", "0", (571, 26))):
        found = [n for n in checked if n["only_every_never"] == value and n["result"] in ("confirmed", "corrected")]
        fixed = sum(n["result"] == "corrected" for n in found)
        check(f"{label}: notes, share corrected", expected, (len(found), share(fixed, len(found))))


def corrections():
    every = lines("corrections.jsonl")
    first, second = (Counter(c[who]["main"] for c in every) for who in ("first", "second"))
    wrong = [[c[who]["severity"] == "wrong" for who in ("first", "second")] for c in every]
    rest = ("advice", "wording", "unclear")

    print("\nWhat each correction fixed")
    check("corrections sorted", 280, len(every))
    for label, name, count in (
        ("missed another place, case or exception", "coverage", 117),
        ("claimed more than its source said", "source", 64),
        ("misread what it cited", "misread", 42),
        ("got the consequence wrong", "consequence", 39),
    ):
        check(label, count, first[name])
        check("  second sorting within two", True, abs(first[name] - second[name]) <= 2)
    check("wrong advice, or only wording", 18, sum(first[name] for name in rest))
    check("  second sorting within two", True, abs(sum(first[n] - second[n] for n in rest)) <= 2)
    check("same main category, percent", 92, share(sum(c["first"]["main"] == c["second"]["main"] for c in every), len(every)))
    check("wrong enough to mislead, by both", 49, sum(all(w) for w in wrong))
    check("wrong enough to mislead, by either", 64, sum(any(w) for w in wrong))


def places():
    both = [p for p in lines("places.jsonl") if p["first_count"]]

    print("\nCorrections that changed a number of places")
    check("found by both agents", 25, len(both))
    check("the number went up", 22, sum(p["new"] > p["old"] for p in both))
    check("found by the second agent alone", 1, len(lines("places.jsonl")) - len(both))


if __name__ == "__main__":
    notes()
    corrections()
    places()
    print(f"\n{failures} failed" if failures else "\nEvery number matches.")
    sys.exit(bool(failures))
