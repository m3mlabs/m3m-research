"""Check local copies, the public calendars and frozen collectors without model calls."""

import argparse
import json
from pathlib import Path

from field_lab.history import digest, git
from native_lab.bundle import VERSIONS, require

from .archive import OUT, load
from .crossover import load_pairs
from .extension import screen
from .freeze import log
from .mapping import read
from .reach import check as reach
from .read import origins
from .reader_archive import load_later, load_readers, materialize
from .setup import ROOT, store_digest
from .window import inventory
from .wording import check
from .wording_archive import load_wording
from .write import base, folder


def validate_base(stores, records):
    for row in records:
        i = row["case"]
        prior = base(stores, i)
        final = folder(stores, i, row["arm"]) / "saved"
        require(
            row["prior"] == store_digest(prior) and row["saved"] == store_digest(final),
            "Cached store changed",
        )
        require(log(final) == log(prior) + row["events"], "Event replay differs")
    lookup = origins(records)
    for arm in ("general", "specific"):
        output = folder(stores / "wording", 20, arm)
        state = json.loads((output / "identity.json").read_text())
        require(state["saved"] == store_digest(output / "saved"), "Wording state changed")
        check(lookup, arm, state["after"])
        events = log(output / "saved")
        require(events[:-1] == log(base(stores, 20)), "Wrong starting state")
        require(
            any(
                events[-1]["reason"] == n["reason"] and n["id"] == events[-1]["id"]
                for n in state["after"]
            ),
            "Missing added event",
        )


def validate_history(source, rows):
    for name, body in screen(source):
        require((OUT / name).read_text() == body, "Later screen drift")
    data = inventory(source)
    reach(rows, data, json.loads((OUT / "forward-reach.json").read_text()))
    pairs = load_pairs()
    require(len(pairs) == 72, "Incomplete writer crossover")
    require(
        git(ROOT, "show", "0e6902b:forward_lab/crossover.py")
        == (ROOT / "forward_lab/crossover.py").read_bytes(),
        "Crossover source changed",
    )
    metadata = read()
    count = 0
    for r in load_readers(history=True) + load_later(history=True) + load_wording(history=True):
        i = r["case"]
        if i not in (20, 28):
            require(metadata[i]["task"] == i, "Missing task")
        materialize(source, r)
        count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--stores", type=Path)
    parser.add_argument("--engine", type=Path)
    a = parser.parse_args()
    records = load(history=True)
    print(
        "Verified calendars, source history and", validate_history(a.source, records), "submitted records"
    )
    if a.stores:
        validate_base(a.stores, records)
        print("Verified 36 initial stores, 108 final copies and two single-note interventions")
    if a.engine:
        for key, path in [
            ("engine", "target/debug/m3m"),
            ("context", "plugins/m3m/context.md"),
            ("skill", "plugins/m3m/skills/m3m/SKILL.md"),
        ]:
            require(
                digest((a.engine / path).read_bytes()) == VERSIONS[key + "_sha256"],
                "Installed file differs",
            )
        print("Matched the original binary, guidance and skill")
