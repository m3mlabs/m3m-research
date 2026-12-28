"""Build an offline, paired view of evidence, selected locations and saved patches."""

from __future__ import annotations

import argparse
from pathlib import Path

from .arrival import CLAIMS, SOURCES, rows
from .audit import extract
from .episodes import BY_NAME
from .measure import LABEL
from .replicate import POINTER
from .report import GAPS, diff, encode
from .run import filename, read, reader_inputs
from .workspace import ROOT

NAMES = {
    "initial-empty": "Empty",
    "initial-actual": "Actual",
    "guided-actual": "Guided writer",
    "initial-pointer": "Generic note",
    "initial-reference": "Curated",
    "initial-inline": "Inline",
    "countdown-empty": "Empty + countdown",
    "countdown-pointer": "Generic + countdown",
    "countdown-reference": "Curated + countdown",
}
FIELDS = (
    "first_current_batch",
    "first_current_channel",
    "first_source_batch",
    "first_source_channel",
    "first_source_line",
    "clause_batch",
    "superseded_delivery",
    "calls_to_current",
    "generated_to_current",
    "first_edit_turn",
    "passed",
    "stop",
    "reused",
)


def material(root, event):
    case = event["case"]
    i = event["block"] - 1
    arm = event["arm"]
    folder = root / event["folder"]
    raw = read(folder / filename(case, arm, i))
    ep = BY_NAME[case]
    writer = {}
    label = None
    if arm == "actual":
        prior = "legacy" if ep.revised else case
        writer = read(folder / filename(prior, "writer", i))
        if writer["memories"]:
            key, _ = extract(prior, writer["memories"])
            label = read(folder / "labels.json")[key]
    mems, inline = reader_inputs(ep, "reference" if arm == "pointer" else arm, writer)
    if arm == "pointer":
        mems[0]["reason"] = POINTER
    assert inline == raw["inline"]
    batches = []
    for j in range(len(raw["turns"])):
        actions = [a for a in raw["actions"] if a["turn"] == j]
        if actions:
            batches.append([a["name"] for a in actions])
    return dict(
        **{k: event[k] for k in FIELDS},
        seconds=raw["seconds"],
        output=raw["output_tokens"],
        prefill=raw["prefill_tokens"],
        calls=len(raw["actions"]),
        submitted=event["passed"] and event["final"],
        batches=batches,
        memories=mems,
        inline=inline,
        audit=label,
        patch=diff(raw["edits"]),
        review_seconds=writer.get("seconds"),
        review_stop=writer.get("stop"),
    )


def build(root, out, full=True):
    tasks = {
        k: dict(
            title=LABEL[k],
            claim=claim,
            gap=GAPS[k][1],
            request=BY_NAME[k].reader,
            searchable=k in SOURCES,
            runs={},
        )
        for k, claim in CLAIMS.items()
    }
    for row in rows(root, full):
        group = tasks[row["case"]]["runs"].setdefault(row["design"] + "-" + row["arm"], [])
        assert len(group) + 1 == row["block"]
        group.append(material(root, row))
    conditions = {k: v for k, v in NAMES.items() if k in tasks["parallel"]["runs"]}
    assert all(len(group) == 8 for task in tasks.values() for group in task["runs"].values())
    html = (ROOT / "templates/contrast.html").read_text()
    assert html.count("__CONTRAST__") == 1
    link = '<a href="incident.html">After the fix</a>' if full else ""
    html = html.replace("__INCIDENT_LINK__", link)
    out.write_text(html.replace("__CONTRAST__", encode(dict(tasks=tasks, conditions=conditions))))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--out", type=Path, default=ROOT / "results" / "contrast.html")
    p.add_argument("--primary-only", action="store_true")
    args = p.parse_args()
    build(args.results, args.out, not args.primary_only)
