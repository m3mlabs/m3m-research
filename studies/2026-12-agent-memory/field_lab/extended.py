"""Additional suite checks after the JUnit dependency gap. Never affect the assigned scores."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

from native_lab.bundle import read

from .assess import keycode, load
from .cases import HISTORIES
from .grade import suite
from .guard import CASE, variant

MODULES = [
    "testing/test_runner.py",
    "testing/test_session.py",
    "testing/test_junitxml.py",
    "testing/test_terminal.py",
]


def extra(rows, source):
    (row,) = (r for r in rows if keycode(r) == CASE)
    parent = row["snapshot"]["parent"]
    output = dict(
        versions={n: version(n) for n in ("xmlschema", "elementpath", "pygments")},
        modules=MODULES,
        checks={},
    )
    for name, base, edits in [
        ("parent", parent, {}),
        ("original_change", HISTORIES["worker"].proposal, {}),
        ("submitted", parent, row["changes"]),
        ("always", parent, variant(row["changes"], "always")),
    ]:
        result = suite(source, "worker", base, edits, tests=bool(edits), modules=MODULES)
        output["checks"][name] = result
        print(name, result["summary"], result["failures"][-4:], flush=True)
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--raw", type=Path)
    g.add_argument("--archive", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--source", type=Path, required=True)
    a = p.parse_args()
    rows = read(a.archive)["rows"] if a.archive else load(a.raw, ["build-1"])
    data = extra(rows, a.source.resolve())
    a.out.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
