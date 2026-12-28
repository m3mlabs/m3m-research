"""Export masked writer records or compare complete independent grades, without changing evidence."""

import argparse
import collections
import io
import json
import statistics
from pathlib import Path

from verify import PAPER, load, records, report, rows
from writers import ARMS, FRAME, active, index, interpret

HEADER = "number\tkey\tgrades\treason"


def form(cards):
    yield HEADER
    for j, card in enumerate(cards, 1):
        yield f"{j}\t{card['key']}\t______\tExplain your decision."


def display(cards):
    yield (PAPER / "claims.md").read_text(encoding="utf-8")
    for i, card in enumerate(cards, 1):
        yield f"\n--- Record {i} | {card['key']} | {card['domain']} ---"
        yield "Account  " + " / ".join(card["account"])
        yield "Selections  " + json.dumps(card["sites"], ensure_ascii=False)
        fields = ", ".join(str(j + 1) for j in card["schema"])
        yield "Linked schema fields  " + (fields or "none")
        yield "Explanation\n" + card["reason"] + "\n"
        for j, f in enumerate(card["fields"], 1):
            yield f"{j}  {f['source']} → {f['output']} ({f['ref']})  {f['rule']}"
            if f["outdated"]:
                yield "   Earlier version  " + f["outdated"]


def validate(cards, file):
    if next(file, "").rstrip("\r\n") != HEADER:
        raise ValueError("Unexpected header")
    graded = {}
    for lineno, line in enumerate(file, 2):
        n, key, marks, reason = line.rstrip("\r\n").split("\t")
        if not (1 <= int(n) <= len(cards)):
            raise ValueError(f"Unknown number on line {lineno}")
        card = cards[int(n) - 1]
        if key in graded or key != card["key"]:
            raise ValueError(f"Check key on line {lineno}")
        if len(marks) != 6 or set(marks) - set("COX?."):
            raise ValueError(f"Expected six grades on line {lineno}")
        for c, f in zip(marks, card["fields"]):
            if c == "O" and not f["outdated"]:
                raise ValueError(f"No superseded rule for {f['output']} on line {lineno}")
        if len(reason.strip()) < 11 or reason.strip() == "Explain your decision.":
            raise ValueError(f"Give a short reason on line {lineno}")
        graded[key] = marks
    if len(graded) != len(cards):
        raise ValueError(f"Expected {len(cards)} records, got {len(graded)}")
    return graded


def paired(masks):
    probes = index(records("ownership-probes"))
    results = {}
    for (job, start, arm), group in index(records("ownership-claims")).items():
        live = list(active(job, group["claims"], masks))
        lookup = probes[(job, start, arm)]["probes"]
        seen = {key for field in lookup.values() for key in field["lookup"]}
        resolved = []
        status = FRAME[job]
        for j in range(6):
            if start == "capture" and status["levels"][j] != "handover":
                continue
            if start == "upkeep" and j not in status["changed"]:
                continue
            clean = not any(c[j] in "OX" for _, c in live)
            found = any(c[j] == "C" and note["key"] in seen for note, c in live)
            resolved.append(int(clean and found))
        assert len(resolved) == (2 if start == "capture" else 3)
        results[job, arm] = statistics.fmean(resolved)
    return results


def summarize(first, other, validate_only):
    scores = paired(other)
    stored = {(r["id"], r["arm"]): float(r["got_lookup"]) for r in rows("ownership-jobs")}
    assert scores.keys() == stored.keys()
    if validate_only:
        assert first == other and all(abs(v - stored[k]) < 1e-9 for k, v in scores.items())
    cells = collections.Counter(pair for key in first for pair in zip(first[key], other[key]))
    print(
        "Records", len(first), "with identical six grades", sum(first[k] == other[k] for k in first)
    )
    print("Rows original grades, columns comparison grades")
    keys = "COX?."
    print("  ", *keys)
    for c in keys:
        print(c, *(cells[c, d] for d in keys))
    either = sum(n for (u, v), n in cells.items() if u == "C" or v == "C")
    print("Complete in both", cells["C", "C"], "of", either, "complete in either")
    jobs = sorted({k for k, a in stored if all((k, op) in stored for op in ARMS)})
    assert len(jobs) > 1
    print("Contrast, jobs, change (points), 97.5% interval, gained, lost, tied")
    for a, b in zip(ARMS, ARMS[1:]):
        for label, dataset in (("Original", stored), ("Comparison", scores)):
            target = (
                load("ownership-results")["contrasts"][b]["got_lookup"]
                if dataset is stored
                else None
            )
            summary = report(
                label + " " + b, [dataset[k, b] - dataset[k, a] for k in jobs], 0.025, target
            )
            print("Sign probability", summary["sign_flip"])


def selftest(cards, original):
    fields = [HEADER]
    for j, card in enumerate(cards, 1):
        k = card["key"]
        fields.append(f"{j}\t{k}\t{original[k]}\tRead back from the original.")
    if cards:
        for invalid in [list(form(cards)), fields[:-1], fields + fields[-1:]]:
            try:
                validate(cards, io.StringIO("\n".join(invalid)))
            except ValueError:
                continue
            raise AssertionError("Incomplete or duplicated assessment accepted")
    return validate(cards, io.StringIO("\n".join(fields)))


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--form", action="store_true")
    group.add_argument("--cards", action="store_true")
    group.add_argument("--compare", type=Path)
    args = parser.parse_args()
    cards = records("ownership-cards")
    if args.form or args.cards:
        for line in (form if args.form else display)(cards):
            print(line)
        return
    first = interpret("ownership")
    if args.compare:
        with args.compare.open(encoding="utf-8-sig") as f:
            other = validate(cards, f)
    else:
        other = selftest(cards, first)
        print("Round trip only. Same ratings on both sides.")
    summarize(first, other, args.compare is None)


if __name__ == "__main__":
    main()
