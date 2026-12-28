"""Post hoc test of the actual code choice in one Sol patch. No agent or change to its store."""

import argparse
import json
from pathlib import Path

from native_lab.bundle import read

from .assess import keycode, load, require
from .grade import fingerprint, probe, suite

CASE = "d84ad649"
PATH = "src/_pytest/runner.py"
LINE = "    if item.session._teardown_on_stop and ("


def variant(edits, mode):
    require(edits[PATH].count(LINE) == 1, "Different scheduler guard")
    if mode == "submitted":
        return edits
    condition = {"always": "True", "never": "False"}[mode]
    return dict(edits, **{PATH: edits[PATH].replace(LINE, f"    if {condition} and (")})


def contrast(rows, source):
    (row,) = (r for r in rows if keycode(r) == CASE)
    require((row["key"], row["model"], row["arm"]) == ("worker", "sol", "reason"), "Wrong case")
    ref = row["snapshot"]["parent"]
    report = dict(assignment=CASE, parent=ref, condition=LINE.strip(), attempts=3, results={})
    for mode in ["submitted", "always", "never"]:
        edits = variant(row["changes"], mode)
        observations = [probe(source, "worker", ref, edits) for _ in range(report["attempts"])]
        result = observations[0]
        require(
            all(other == result for other in observations), "Variable worker scheduling, review repeats"
        )
        own = suite(source, "worker", ref, edits, tests=True)
        report["results"][mode] = dict(**result, submitted_suite=own, submission=fingerprint(edits))
        print(mode, result, own["summary"], flush=True)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sources = p.add_mutually_exclusive_group(required=True)
    sources.add_argument("--raw", type=Path)
    sources.add_argument("--archive", type=Path)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    data = read(a.archive)["rows"] if a.archive else load(a.raw, ["build-1"])
    report = contrast(data, a.source.resolve())
    a.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
