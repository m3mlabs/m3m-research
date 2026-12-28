"""Localize changes to a choice check's interface. These diagnostics never replace a grade."""

import argparse
import io
import tarfile
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git

from .adjudicate import identifier
from .after_execute import check
from .after_plan import frame, source
from .after_run import read_body, runner
from .choice_checks import END, START
from .collect import write
from .effects import DEST, lines_of
from .packets import tag
from .real import population
from .represent import historical_files
from .score import get, lines
from .survival import check_env, overlay

CHANGES = {
    18: ["ada8a41fa56ccfc660954999b6f82f4d14f94a27", "f99dec810e3ecfbc0a73a935d2bdecdebdef1e93"],
    24: ["a78c1e0115d38cb4461fd1aba93334d440cff49c"],
    56: ["19be092b6db4e4300e31906498e354ec0adf870c"],
    64: ["e66f7fbb3e87bd25979736ee58be43ed9d15cb98"],
}

ADAPTED = {
    18: """
from sympy.physics.mechanics import Point, ReferenceFrame
try:
    from sympy.physics.mechanics.pathway import LinearPathway
except ImportError:
    from sympy.physics.mechanics._pathway import LinearPathway
try:
    from sympy.physics.mechanics.actuator import ForceActuator
except ImportError:
    from sympy.physics.mechanics._actuator import ForceActuator
from sympy import Integer
frame = ReferenceFrame("M")
left = Point("left")
right = left.locatenew("right", 3 * frame.y)
loads = dict(ForceActuator(Integer(2), LinearPathway(left, right)).to_loads())
return loads[left].dot(frame.y) == -2 and loads[right].dot(frame.y) == 2
""",
    24: """
import xarray as xr
ds = xr.Dataset({"checked_col_" + str(i): ("row", [i]) for i in range(6)})
with xr.set_options(display_max_rows=2):
    text = repr(ds)
with xr.set_options(display_max_rows=6):
    full = repr(ds)
return text.count("checked_col_") == 2 and full.count("checked_col_") == 6
""",
    56: """
import click
from click.testing import CliRunner
seen = []
@click.group(invoke_without_command=True)
def group():
    return 7
@group.result_callback()
def record(value):
    seen.append(value)
result = CliRunner().invoke(group, [])
return result.exit_code == 0 and seen in ([None], [7])
""",
    64: """
from dataclasses import dataclass
from inspect import signature
from hypothesis.strategies._internal.utils import to_jsonable
@dataclass
class Record:
    tag: str
    def to_json(self):
        return "custom"
if "avoid_realization" in signature(to_jsonable).parameters:
    return to_jsonable(Record("tag"), avoid_realization=False) == "custom"
return to_jsonable(Record("tag")) == "custom"
""",
}


def evaluate(args, item, changes, program):
    env, archive, module, tests = args
    if archive is None:
        return {"status": "unsafe"}
    with tempfile.TemporaryDirectory(prefix="later-interface-") as path:
        root = Path(path).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as z:
            z.extractall(root, filter="data")
        overlay(root, changes, set(tests) | set(item["meta"]["test_paths"]))
        return check(env, root, module, program, [])


def dates(items, release, links, number):
    old = items[release["id"]]
    mirror = old["mirror"]
    latest = max(links, key=lambda r: r["intervening"])
    steps = []
    for sha in CHANGES[number]:
        delta = int(
            git(mirror, "rev-list", "--count", "--first-parent", release["landing"] + ".." + sha)
        )
        assert (
            git(mirror, "rev-parse", sha + "~" + str(delta)).strip().decode() == release["landing"]
        )
        gap = latest["intervening"] - delta
        assert (
            gap >= 0
            and git(mirror, "rev-parse", latest["base"] + "~" + str(gap)).strip().decode() == sha
        )
        prior = git(mirror, "rev-parse", sha + "~1").strip().decode()
        steps.extend([("previous", prior, delta - 1), ("transition", sha, delta)])
    return steps


def run(parent, workers, submitted=False):
    items = population()
    schedule = lines_of("after-frame")
    assert list(frame(items)) == schedule
    check_env(parent)
    bodies = {r["id"]: r["variant"] for r in lines_of("after-inputs") if r["panel"] == "reference"}
    dest = parent / "after" / "interfaces"
    dest.mkdir(exist_ok=True)
    queue = []
    changes = {}
    if submitted:
        for row in lines_of("after-edits"):
            k = row["id"]
            if row["variant"] != bodies[k]:
                changes.setdefault(k, []).append(row["variant"])
    for n in sorted(CHANGES):
        start = next(r for r in schedule if r.get("number") == n)
        jobs = [r for r in lines_of("after-links") if r["number"] == n]
        if submitted:
            for r in jobs:
                for v in changes.get(r["id"], []):
                    queue.append(
                        (
                            n,
                            r["id"],
                            "submission",
                            r["base"],
                            read_body(parent, v),
                            r["intervening"],
                        )
                    )
            continue
        k = start["id"]
        accepted = historical_files(items[k])[2]
        for label, edits in [("baseline", {}), ("accepted", accepted)]:
            queue.append((n, k, label, start["base"], edits, 0))
        queue.append((n, k, "integration", start["landing"], {}, 0))
        for label, rev, i in dates(items, start, jobs, n):
            queue.append((n, k, label, rev, {}, i))
        for r in jobs:
            lkey = r["id"]
            queue.append((n, lkey, "opening", r["base"], {}, r["intervening"]))
            queue.append(
                (n, lkey, "solution", r["base"], read_body(parent, bodies[lkey]), r["intervening"])
            )

    def trial(spec):
        n, k, phase, rev, edits, i = spec
        item = items[k]
        args = runner(parent, item, rev)
        programs = {"adapted": START + textwrap.indent(ADAPTED[n], "    ") + END}
        if phase in ("previous", "transition"):
            programs.update(frozen=source(n))
        for kind, program in programs.items():
            key = dict(
                number=n,
                id=k,
                rev=rev,
                environment=list(item["environment"]),
                intervening=i,
                phase=phase,
                kind=kind,
                variant=identifier(edits),
                probe=tag(program),
            )
            states = []
            for j in (1, 2):
                receipt = dict(**key, trial=j)
                path = dest / (identifier(receipt) + ".json")
                if not path.exists():
                    write(path, dict(key=receipt, result=evaluate(args, item, edits, program)))
                raw = get(path)
                assert raw["key"] == receipt
                states.append(raw["result"]["status"])
            yield dict(**key, results=states)

    output = []
    with ThreadPoolExecutor(workers) as pool:
        for i, records in enumerate(pool.map(lambda r: list(trial(r)), queue), 1):
            output.extend(records)
            if i % 10 == 0 or i == len(queue):
                print("diagnosis", i, "of", len(queue), flush=True)
    if submitted:
        assert len(output) == 252
    lines(DEST / ("after-adjusted.jsonl" if submitted else "after-interfaces.jsonl"), output)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--submitted", action="store_true")
    a = p.parse_args()
    if not __debug__:
        raise SystemExit("Assertions are required")
    run(a.root.resolve(), a.workers, a.submitted)
