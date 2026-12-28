"""Isolate the newline behavior from a third feature in the bundled Black release.

The primary probe remains frozen. It assumes module docstring detection is
already stable, which is false on this parent. In the corrected probe turn on
only that prerequisite at runtime, with normal preview disabled. Independently
require the unrelated detection mode to remain selectable in submitted edits.
"""

import argparse
import json
from pathlib import Path

from native_lab.bundle import require

from .archive import OUT
from .checks import result
from .read import tasks
from .runtime import checkout, overlay, run_sandbox

SCRIPT = r'''
import json
from black import Mode,format_str
from black.mode import Preview

def works(mode):
    opening='"""a\n'+'z'*87
    expected=opening+'\n"""\n'
    return all(format_str(opening+end,mode=mode)==expected for end in ['"""\n','\n"""\n'])

detect=getattr(Preview,'unify_docstring_detection',None)
newline=getattr(Preview,'docstring_check_for_newline',None)
features={detect}if detect else set()
print(json.dumps(dict(
    prerequisite=detect is not None,
    default=works(Mode()),
    preview=works(Mode(preview=True)),
    with_detection=works(Mode(enabled_features=features)),
    positive_control=works(Mode(enabled_features=features|({newline}if newline else set()))),
)))
'''


def observe(source, rev, edits):
    with checkout(source, "black", rev) as root:
        overlay(root, edits)
        p = run_sandbox(root.parent, [root / "src"], ["-c", SCRIPT], cwd=root)
        return json.loads(p.stdout)


def correct(tests, p):
    old = next(e for e in tests if e["name"] == "Stable docstring newline behavior")
    gate = result(
        "Newline with only module detection enabled",
        p["with_detection"] and p["preview"],
        "Also ran the original check without the prerequisite, which "
        + ("passed." if old["ok"] else "failed."),
        "task",
    )
    retained = result(
        "Separate detection flag retained",
        p["prerequisite"],
        "The task only retires two other flags.",
        "boundary",
    )
    return [gate if e == old else e for e in tests] + [retained]


def verify(source):
    task = next(t for t in tasks() if t["case"] == 6)
    records = {k: observe(source, task[k], {}) for k in ("parent", "commit")}
    require(
        records == json.loads((OUT / "forward-docstring.json").read_text()), "Newline calibration drift"
    )
    require(
        not records["parent"]["with_detection"] and records["parent"]["positive_control"],
        "The prerequisite alone must not solve the requested change",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    verify(parser.parse_args().source)
    print("Verified the newline calibration on the original parent and bundled release")
