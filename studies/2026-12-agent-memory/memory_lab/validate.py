"""Regrade both local archives in a temporary directory. No inference or CLI needed."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from . import (
    allowance,
    arrival,
    audit,
    budget,
    contrast,
    disposition,
    evidence,
    guidance,
    incident,
    interactions,
    measure,
    repair,
    replicate,
    report,
    rewards,
    sensitivity,
    sequence,
)
from .run import read, save
from .workspace import ROOT

EXPECTED = dict(
    pilot=400,
    backend=48,
    countdown=48,
    pointer=64,
    interactions=120,
    guidance=136,
    repair=24,
    upkeep=32,
)
EXPECTED["upkeep-pooled"] = 32
HISTORICAL = ("history", "history-pooled")
TOTALS = ("logical", "physical", "calls", "generated", "prefill", "seconds")


def resources(root):
    counts = {}
    for folder, n in EXPECTED.items():
        items = [read(p) for p in sorted((root / folder).glob("??-*.json"))]
        assert len(items) == n
        physical = [r for r in items if not r.get("reused")]
        counts[folder] = dict(
            logical=n,
            physical=len(physical),
            calls=sum(len(r["actions"]) for r in physical),
            generated=sum(r["output_tokens"] for r in physical),
            prefill=sum(r["prefill_tokens"] for r in physical),
            seconds=round(sum(r["seconds"] for r in physical), 3),
            stops=dict(Counter(r["stop"] for r in physical)),
        )
    for folder in HISTORICAL:
        panel = read(root / folder / "summary.json")
        stats = panel["physical"]
        assert panel["count"] == 4
        counts[folder] = dict(
            logical=9 * panel["count"],
            physical=stats["n"],
            **{k: stats[k] for k in ("calls", "generated", "prefill", "seconds", "stops")},
        )
    return dict(
        panels=counts,
        total={k: round(sum(v[k] for v in counts.values()), 3) for k in TOTALS},
    )


def unpack(path, root, allowed):
    with ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError(f"Corrupt study archive {path.name}")
        for item in z.infolist():
            name = Path(item.filename)
            if not name.parts or name.is_absolute() or ".." in name.parts or name.parts[0] not in allowed:
                raise ValueError(f"Unexpected path {name}")
            if name.parts[0] in HISTORICAL and name.name not in ("summary.json", "comparison.json"):
                raise ValueError("Historical traces must remain private")
            if (root / name).exists():
                raise ValueError(f"Duplicate path {name}")
            z.extract(item, root)


def primary(root):
    d = root / "pilot"
    summary, rows = measure.summarize(d, 8)
    assert len(rows) == EXPECTED["pilot"]
    labels = read(d / "labels.json")
    summary["audit"] = audit.attach(rows, labels)
    assert summary["audit"] == read(d / "audit.json")
    assert audit.packets(rows) == read(d / "blind.json")
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        result = evidence.export(out, summary, rows)
        assert result == read(d / "evidence.json")
        report.build(summary, rows, out / "report.html")
        for filename in ("report.html", "rollouts.csv"):
            assert (out / filename).read_bytes() == (d / filename).read_bytes(), filename
    assert summary == read(d / "summary.json")
    return summary["physical"]


def produced(root, files, fn):
    """Compare regenerated outputs in the disposable extraction to the originals."""
    before = {f: (root / f).read_bytes() for f in files}
    fn()
    for f, b in before.items():
        assert (root / f).read_bytes() == b, f"Replay differs for {f}"


def panels(root):
    pilot = root / "pilot"
    for name, fn in [
        ("countdown", budget.comparison),
        ("backend", replicate.compare_backend),
        ("pointer", replicate.compare_pointer),
    ]:
        d = root / name
        assert read(d / "manifest.json")["original"] == read(pilot / "manifest.json")
        assert fn(pilot, d) == read(d / "comparison.json")
    assert max(read(root / "backend/preflight.json").values()) < 0.001
    for name in ["upkeep", "upkeep-pooled"]:
        d = root / name
        records = disposition.rows(d)
        assert disposition.analyze(records, read(d / "labels.json")) == read(d / "disposition.json")
    assert allowance.compare(root, "upkeep") == read(root / "upkeep-pooled/comparison.json")
    assert repair.summarize(root) == read(root / "repair/summary.json")
    produced(root, ["incident.html", "facts/recovery.json"], lambda: incident.build(root))
    assert read(root / "runtime/lm.json")["hashes"] == read(root / "runtime/vlm.json")["hashes"]
    # The historical source and responses are deliberately absent. Validate
    # the available totals without claiming to have regraded the private rows.
    historical = read(root / "history-pooled/comparison.json")
    for name, key in zip(HISTORICAL, ("initial", "pooled")):
        stats = read(root / name / "summary.json")["physical"]
        for k, v in stats.items():
            assert historical[key][k] == v
    produced(
        root,
        ["interactions/comparison.json", "interactions/decisions.csv"],
        lambda: interactions.analyze(root),
    )
    produced(
        root,
        ["guidance/comparison.json", "guidance/rollouts.csv"],
        lambda: guidance.analyze(root, read(root / "guidance/labels.json")),
    )
    produced(
        root, ["facts/arrivals.csv", "facts/arrivals.json"], lambda: arrival.export(root, root / "facts")
    )
    produced(root, ["contrast.html"], lambda: contrast.build(root, root / "contrast.html"))
    produced(
        root,
        ["facts/sequences.csv", "facts/sequences.json"],
        lambda: sequence.export(root, root / "facts"),
    )
    assert sensitivity.analyze(root) == read(root / "facts/sensitivity.json")
    produced(
        root, ["facts/rewards.json", "facts/rewards.csv"], lambda: rewards.export(root, root / "facts")
    )
    tally = resources(root)
    assert tally == read(root / "resources.json")
    return tally["total"]


def validate(folder, primary_only=False):
    if not __debug__:
        raise RuntimeError("Run validation without the -O optimization flag")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        unpack(folder / "pilot.zip", root, {"pilot"})
        result = primary(root)
        print("Primary regraded", result, flush=True)
        if primary_only:
            return
        allowed = (
            (set(EXPECTED) - {"pilot"})
            | set(HISTORICAL)
            | {"facts", "contrast.html", "incident.html", "resources.json", "runtime"}
        )
        unpack(folder / "controls.zip", root, allowed)
        save(root / "clauses.json", read(folder / "clauses.json"))
        totals = panels(root)
        print("Synthetic follow-ups regraded. Historical totals checked from summaries only.")
        print(totals)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--primary-only", action="store_true")
    args = p.parse_args()
    validate(args.results, args.primary_only)
