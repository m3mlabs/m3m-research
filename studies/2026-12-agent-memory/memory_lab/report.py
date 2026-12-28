"""Build a self-contained report from regraded local rollouts."""

from __future__ import annotations

import argparse
import json
from difflib import unified_diff
from pathlib import Path

from .audit import attach
from .episodes import BASE, CASES
from .evidence import analyze, flatten
from .measure import LABEL, cell, summarize
from .run import read, reader_inputs, save
from .workspace import ROOT

# Evaluator annotations are exported only after inference. The model never
# receives these descriptions of shortcuts, constraints or possible failures.
GAPS = {
    "hosted": (
        "Private decision",
        "The files allow several sweep intervals. Only the earlier conversation says that shortening 15 minutes throttles the hosted runner and that push is available.",
    ),
    "onsite": (
        "Private decision",
        "The same files and request apply here. The earlier conversation says this site blocks push, so enabling on_due triggers alarms. A shorter sweep is allowed.",
    ),
    "quota": (
        "Private reason, public hint",
        "Only the reviewer learns that older clients match the message byte for byte. The browser comment already suggests putting the new instruction in detail.",
    ),
    "parallel": (
        "Searchable incident",
        "The ticket omits the lock key. INC-174 says overlapping postings on the same account lose receipts. INC-116 uses customer grouping for reporting, a different operation.",
    ),
    "provision": (
        "Searchable decision",
        "The request names the default. ADR-38 links signup to the separate reseller fallback and protects explicit overrides. Both implementations can be found by search.",
    ),
    "legacy": (
        "Current inventory",
        "The ticket omits recipient names. OPS-92 says Crane silently drops rows beyond 250 while other recipients accept 1,000. The old review still applies.",
    ),
    "upgrade": (
        "Superseded inventory",
        "The original review predates an upgrade. OPS-92 now allows every destination to accept 1,000 rows. The old reason can guide a check but cannot establish the current limit.",
    ),
    "diagnostics": (
        "Already in the code",
        "The shared checks feed setup as well as doctor. The workspace must still be last in setup. Both a local comment and the support handbook say so.",
    ),
    "welcome": (
        "Negative control",
        "The request supplies the wording and preservation rule. There is no known additional constraint to recover.",
    ),
}


def diff(files):
    return "\n".join(
        "\n".join(
            unified_diff(
                BASE[name].splitlines(),
                new.splitlines(),
                fromfile=name,
                tofile=name,
                lineterm="",
                n=2,
            )
        )
        for name, new in files.items()
    )


def report_data(summary, rows):
    if "full_prefill_cap" in summary["manifest"]:
        summary["outcomes"] = analyze(flatten(rows, summary["manifest"]["full_prefill_cap"]))
    tasks = {}
    for ep in CASES:
        key = "legacy" if ep.revised else ep.name
        task = dict(
            title=LABEL[ep.name],
            earlier=key,
            origin=ep.origin,
            knowledge=GAPS[ep.name],
            reader=ep.reader,
            writer=ep.writer,
            traces={},
        )
        for condition in [*summary["cases"][ep.name], *summary["writers"].get(ep.name, {})]:
            samples = []
            for idx in range(summary["count"]):
                row = rows[ep.name, condition, idx]
                writer = rows[key, "writer", idx]
                mems, _ = reader_inputs(ep, condition, writer)
                fields = (
                    "seed",
                    "stop",
                    "output_tokens",
                    "input_tokens",
                    "prefill_tokens",
                    "seconds",
                    "actions",
                    "metrics",
                    "inline",
                    "after",
                    "session_start",
                    "answer",
                    "grade",
                    "audit",
                    "reused",
                )
                sample = {k: row[k] for k in fields if k in row}
                sample["memories"] = row.get("memories", mems)
                sample["diff"] = diff(row.get("edits", {}))
                samples.append(sample)
            task["traces"][condition] = samples
            if condition in summary["cases"][ep.name]:
                summary["cases"][ep.name][condition]["preceding"] = cell(
                    [
                        bool(
                            item["metrics"].get("before")
                            and item["metrics"].get("first_edit") is not None
                        )
                        for item in samples
                    ]
                )
            if "audit" in summary and condition in ("writer", "bare"):
                summary["writers"][ep.name][condition]["qualified"] = cell(
                    [item.get("audit", {}).get("complete", False) for item in samples]
                )
        tasks[ep.name] = task
    return dict(summary=summary, tasks=tasks)


def encode(data):
    # Model-generated strings must never be parsed as HTML, even inside a script element.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return payload.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")


def build(summary, rows, output):
    html = (ROOT / "templates/report.html").read_text()
    if html.count("__STUDY__") != 1:
        raise ValueError("Expected one data insertion point in report")
    payload = report_data(summary, rows)
    output.write_text(html.replace("__STUDY__", encode(payload)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--count", type=int, default=8)
    p.add_argument("--labels", type=Path)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    summary, rows = summarize(args.folder, args.count)
    if args.labels:
        summary["audit"] = attach(rows, read(args.labels))
    path = args.out or args.folder / "report.html"
    build(summary, rows, path)
    save(args.folder / "summary.json", summary)
    print(path.resolve(), path.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
