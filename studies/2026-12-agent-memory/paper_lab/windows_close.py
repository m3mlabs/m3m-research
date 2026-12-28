"""Freeze clock-limited prefixes without grades. Continue only under clock-extension.md."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from . import continuity, replication
from .effects import DEST, lines_of
from .handoff import previous
from .packets import tag
from .score import get, integrity, stable

PANELS = {"replication": replication.CUTOFF, "continuity": continuity.CLOSE}
END = datetime(2026, 12, 23, 21, 0, tzinfo=timezone.utc)


def directory(parent, name):
    return parent / "real" / name if name == "replication" else parent / name


def file(name):
    return DEST / (name + "-first-window.json")


def delivered(parent, name):
    entries = []
    seen_gap = False
    root = directory(parent, name)
    for slot in lines_of(name):
        k = slot["id"]
        i = slot.get("copy", 0)
        for a in slot["arms"]:
            if name == "replication":
                path = root / f"{k}.{i}.{a}.json"
                digest = None
                if path.exists():
                    raw = get(path)
                    assert (raw["id"], raw["arm"], raw["copy"]) == (k, a, i)
                    digest = tag(raw["visible"])
            else:
                receipt = previous(root / k / a)
                digest = integrity(receipt)["hashes"]["session.json"] if receipt else None
            if digest is None:
                seen_gap = True
            else:
                assert not seen_gap
                entries.append(dict(id=k, copy=i, arm=a, digest=digest))
    return entries


def below(parent, name):
    meter = directory(parent, name) / "opus.meter"
    if not meter.exists():
        return 0
    rows = [json.loads(x) for x in meter.read_text().splitlines()]
    assert all(v["windows"] for v in rows)
    maximum = max(w["used"] for v in rows for w in v["windows"])
    if maximum >= 76:
        raise SystemExit("Reached original subscription guard")
    return maximum


def seal(parent, name):
    box = file(name)
    entries = delivered(parent, name)
    if box.exists():
        prior = get(box)
        assert entries[: len(prior["entries"])] == prior["entries"]
        return prior
    planned = 2 * len(lines_of(name))
    now = datetime.now(timezone.utc)
    clock = len(entries) < planned
    if clock and now < PANELS[name]:
        raise SystemExit("Original allocation is open")
    assert len(entries) % 2 == 0
    if clock:
        below(parent, name)
    data = dict(
        phase="clock" if clock else "complete",
        n=planned,
        sealed=now.isoformat(),
        cutoff=PANELS[name].isoformat(),
        entries=entries,
    )
    stable(box, json.dumps(data, sort_keys=True, indent=2) + "\n")
    print(name, len(entries), "of", planned, "sealed before analysis")
    return data


def extend(parent, name, retry):
    assert all(file(n).exists() for n in PANELS)
    now = datetime.now(timezone.utc)
    if now < max(PANELS.values()) or now >= END:
        raise SystemExit("Outside the additional collection window")
    for n in PANELS:
        below(parent, n)
    for n in PANELS:
        first = seal(parent, n)
        if n == name:
            break
        assert len(delivered(parent, n)) == first["n"]
    assert first["phase"] == "clock"
    if name == "replication":
        replication.collect(parent / "real", retry, close=END)
    else:
        continuity.collect(parent, retry, close=END)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["check", "seal", "extend"])
    p.add_argument("panel", choices=list(PANELS))
    p.add_argument("--parent", required=True, type=Path)
    p.add_argument("--retry", action="store_true")
    a = p.parse_args()
    parent = a.parent.resolve()
    if a.phase == "check":
        print(
            len(delivered(parent, a.panel)),
            2 * len(lines_of(a.panel)),
            PANELS[a.panel],
            END,
            below(parent, a.panel),
        )
    elif a.phase == "seal":
        seal(parent, a.panel)
    else:
        extend(parent, a.panel, a.retry)
