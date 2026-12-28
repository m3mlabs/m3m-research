"""Count actual analytical sessions and tokens once, reconciling them to saved receipts."""

import argparse
import collections
import csv
import io
import json
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1] / "paper"
SOURCES = {
    "contracts": "sessions",
    "writers": "handoff-writers",
    "additional": "additional-writers",
    "handoff": "handoff-sessions",
    "joined": "joined-sessions",
    "inline": "inline-sessions",
    "ownership": "ownership-writers",
    "continuity": "continuity-sessions",
    "field": "field-repairs",
    "tickets": "tickets-sessions",
    "merge": "merge-sessions",
    "unmarked": "unmarked-sessions",
    "slate_writer": "slate_writer-sessions",
    "slate_reader": "slate_reader-sessions",
    "authors": "authors",
    "local": "local-repairs",
    "direct": "direct-repairs",
    "strong": "strong-repairs",
    "replication": "replication-repairs",
    "triage_author": "triage-writers",
    "triage": "triage-repairs",
    "forecast": "forecast-writers",
    "integration": "author-sessions",
    "argo": "argo-replies",
    "ratify-qwen": "ratify-qwen-sessions",
    "ratify-opus": "ratify-opus-sessions",
    "supersession": "supersession-sessions",
    "receipts": "receipts-sessions",
    "units": "units-sessions",
    "queue_writer": "queue_writer-sessions",
    "queue_reader": "queue_reader-sessions",
    "late_writer": "late_writer-sessions",
    "late_reader": "late_reader-sessions",
    "quiet": "quiet-sessions",
}
NATIVE = {
    "contracts",
    "writers",
    "additional",
    "handoff",
    "joined",
    "inline",
    "ownership",
    "continuity",
    "field",
    "tickets",
    "merge",
    "unmarked",
}
MODELS = {
    "astra": "astra",
    "opus": "opus",
    "claude-opus-5-5": "opus",
    "Qwen4-35B-A3B-4bit": "qwen4",
    "qwen4": "qwen4",
}
FIELDS = ("input", "read", "write", "output")


def read(name):
    with (PAPER / (name + ".csv")).open(newline="", encoding="utf8") as f:
        return list(csv.DictReader(f))


def groups(panel):
    if (
        panel == "integration"
        and not json.loads((PAPER / "author-results.json").read_text())["author"]["observed"]
    ):
        return
    if (
        panel.startswith("late_")
        and not json.loads((PAPER / "late-results.json").read_text())["costs"]["calls"][panel]
    ):
        return
    if (
        panel.startswith("queue_")
        and not json.loads((PAPER / "queue-results.json").read_text())["calls"][panel]
    ):
        return
    if (
        panel.startswith("ratify-") or panel in ("supersession", "receipts", "units", "quiet")
    ) and not json.loads((PAPER / (panel + "-results.json")).read_text())["calls"]:
        return
    if panel == "argo":
        cells = [
            json.loads(line) for line in (PAPER / "argo-replies.jsonl").read_text().splitlines()
        ]
    else:
        cells = read(SOURCES[panel])
    groups = collections.defaultdict(list)
    for r in cells:
        if panel == "forecast" and r["status"] in ("no_site", "missing"):
            continue
        key = MODELS[r.get("model", "qwen4")]
        groups[key].append(r)
    for model, entries in sorted(groups.items()):
        actual = [r for r in entries if not r.get("reuse")]
        if panel in NATIVE:
            assert len({r["session_hash"] for r in actual}) == len(actual)
        if model == "qwen4":
            assert all(int(r.get(k, 0)) == 0 for r in actual for k in ("read", "write"))
        totals = {k: sum(int(r.get(k, 0)) for r in actual) for k in FIELDS}
        assert all(
            int(r["input"]) + int(r.get("write", 0)) + int(r.get("read", 0)) > 0 for r in actual
        )
        yield dict(
            panel=panel,
            model=model,
            mode="agent" if panel in NATIVE else "fixed",
            entries=len(entries),
            fresh_sessions=len(actual),
            reused=len(entries) - len(actual),
            **totals,
        )


def check(rows):
    receipts = read("conduct-receipts")
    allocated = collections.Counter(
        (r["panel"], r["model"]) for r in receipts if r["state"] == "sealed"
    )
    assert allocated == {(r["panel"], r["model"]): r["fresh_sessions"] for r in rows}
    shared = collections.Counter(r["panel"] for r in receipts if r["state"] == "reuse")
    for panel in SOURCES:
        # Identical native inputs are represented by a single physical session.
        count = sum(r["reused"] for r in rows if r["panel"] == panel)
        coincident = 5 if panel == "field" else 0
        if panel == "tickets":
            coincident = json.loads((PAPER / "ticket-results.json").read_text())["reused"]
        if panel == "unmarked":
            coincident = json.loads((PAPER / "unmarked-results.json").read_text())["shared"]
        assert count == shared[panel] + coincident


def show(rows):
    for model in ("astra", "opus", "qwen4"):
        selected = [r for r in rows if r["model"] == model]
        print(
            model, {k: sum(r[k] for r in selected) for k in ("fresh_sessions", "reused") + FIELDS}
        )
    print("Actual agent sessions", sum(r["fresh_sessions"] for r in rows if r["mode"] == "agent"))
    print("Actual fixed calls", sum(r["fresh_sessions"] for r in rows if r["mode"] == "fixed"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--only", nargs="+", choices=list(SOURCES))
    a = parser.parse_args()
    results = [r for k in a.only or SOURCES for r in groups(k)]
    show(results)
    if a.only:
        assert not a.write
        return
    check(results)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(results[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    path = PAPER / "usage.csv"
    if a.write and not path.exists():
        path.write_bytes(out.getvalue().encode())
    assert path.read_bytes() == out.getvalue().encode()


if __name__ == "__main__":
    main()
