"""Inspect what a fourth session receives after a real agent-generated regression."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from .episodes import BASE, BY_NAME
from .measure import normalize
from .repair import ARMS, EP, FACT, HANDBOOK, INCIDENT, SEEDS, origins, path_for, score, summarize
from .report import encode
from .run import read, save
from .workspace import ROOT

TEXT = BASE[HANDBOOK] + INCIDENT
LINE = TEXT.splitlines().index(FACT) + 1


def linked(spans):
    for span in spans:
        path, _, numbers = span.partition(":")
        if path == HANDBOOK:
            if not numbers:
                return True
            begin, _, end = numbers.partition("-")
            if int(begin) <= LINE <= int(end or begin):
                return True
    return False


def delivered(future, reason):
    """The existence of a record in lookup does not imply delivery by a read."""
    notice = future["start"] + "\n" + future["hook"]
    text = normalize(notice)
    entries = [
        dict(
            spans=e["spans"],
            previous=reason == e["reason"],
            delivered=normalize(e["reason"]) in text,
            linked=linked(e["spans"]),
            reason=e["reason"],
        )
        for e in future["entries"]
    ]
    return dict(
        entries=entries,
        new_delivered=any(e["delivered"] and not e["previous"] for e in entries),
        new_linked=any(e["linked"] and not e["previous"] for e in entries),
        warning="open drift:" in notice or "(broken)" in notice,
        notice=notice.strip(),
    )


def outcome(row, prior):
    checks = score(row, prior)
    receipt = delivered(row["future"], prior["reason"])
    old = checks["old_recalled"]
    assert any(e["previous"] and e["delivered"] for e in receipt["entries"]) == old
    return dict(
        **checks,
        **receipt,
        stop=row["stop"],
        seconds=row["seconds"],
        calls=len(row["actions"]),
        code=row["edits"][EP.focus],
        tools=[
            dict(
                batch=a["turn"] + 1,
                command=a["args"].get("command", ""),
                result=a["output"],
                delivered=a["delivered"],
            )
            for a in row["actions"]
            if a["name"] == "m3m"
        ],
    )


def totals(items):
    return dict(
        n=len(items),
        passed=sum(r["passed"] for r in items),
        old_after_fix=sum(r["passed_old_recalled"] for r in items),
        old_without_warning_after_fix=sum(r["passed_old_recalled"] and not r["warning"] for r in items),
        old_and_new_after_fix=sum(r["passed_old_recalled"] and r["new_delivered"] for r in items),
        changed=sum(r["changed_record"] for r in items),
        updated_with_evidence=sum(r["changed_record"] and r["new_linked"] for r in items),
        new_points_to_evidence=sum(r["new_linked"] for r in items),
        hook_notes=dict(Counter(sum(e["delivered"] for e in r["entries"]) for r in items)),
    )


def build(root):
    assert summarize(root) == read(root / "repair/summary.json")
    histories = {}
    for i, prior in origins(root / "pilot").items():
        runs = []
        for j, seed in enumerate(SEEDS):
            raw = {a: read(path_for(root / "repair", i, j, a)) for a in ARMS}
            runs.append(dict(seed=seed, **{k: outcome(v, prior) for k, v in raw.items()}))
        histories[i + 1] = dict(
            reason=prior["reason"],
            code=prior["before"][EP.focus],
            command=prior["link"]["command"],
            runs=runs,
        )
    summary = {a: totals([r[a] for h in histories.values() for r in h["runs"]]) for a in ARMS}
    data = dict(
        histories=histories,
        totals=summary,
        packet=TEXT,
        line=LINE,
        reviewer=EP.writer,
        original=BY_NAME["quota"].reader,
        repair=EP.reader,
    )
    template = (ROOT / "templates/incident.html").read_text()
    assert template.count("__INCIDENT__") == 1
    (root / "incident.html").write_text(template.replace("__INCIDENT__", encode(data)))
    (root / "facts").mkdir(exist_ok=True)
    save(root / "facts/recovery.json", summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    build(p.parse_args().results)
