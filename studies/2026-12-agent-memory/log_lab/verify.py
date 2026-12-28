"""Recompute the study without invoking any model. Optional isolated executable checks."""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from field_lab.history import pack
from forward_lab.freeze import log
from forward_lab.reader_archive import materialize
from forward_lab.setup import store_digest
from native_lab.bundle import require

from . import attrs_results, field_packet, packets
from .archive import assignments
from .attrs_logs import positions
from .discussion import record
from .field import TASKS, corpus
from .frame import ROOT, read
from .ordinary import inputs_ordinary
from .trials import inputs

BASE = ROOT / ".cache"
CACHE = BASE / "history-20261222"
PY = Path(sys.executable)
FORWARD = BASE / "forward-py/bin/python"
PUBLIC = CACHE / "validation/bin/python"
M3M = BASE / "native-0.1.2"


def run(name, *flags, python=PY):
    print("Verifying", name, *(str(x) for x in flags[:1] if not str(x).startswith("--")), flush=True)
    child = subprocess.run(
        [python, "-B", "-m", "log_lab." + name, *flags], cwd=ROOT, text=True, capture_output=True
    )
    if child.returncode:
        raise RuntimeError(f"{name} failed\n{child.stdout[-700:]}\n{child.stderr[-1200:]}")


def trials():
    for panel in ["capture", "discovery", "ordinary"]:
        dest = CACHE / ("ordinary" if panel == "ordinary" else "native")
        for r in packets.participants(panel):
            yield r, dest / r["model"] / f"{r['order']:02d}"
    for panel, mod in [("field", field_packet), ("relay", attrs_results)]:
        for r in mod.participants():
            yield r, CACHE / panel / r["model"] / str(r["case"]) / r["arm"]


def stored(a):
    count = 0
    for r, folder in trials():
        saved = folder / "saved"
        require(store_digest(saved) == r["saved"], "Study store changed")
        events = log(saved)
        split = len(events) - len(r["events"])
        require(split == len(r["initial"]) and events[split:] == r["events"], "Event disagreement")
        materialize(a.source, r)
        count += 1
    require(count == 102, "Missing assignment")
    print(count, "stores and submissions independently reopened", flush=True)
    args, ranking = inputs_ordinary(a)
    require(ranking == read("ranking"), "Changed ranking")
    for panel, idx in [("ordinary", args[-1]), ("discovery", inputs(a)[-1])]:
        require(idx == packets.read(packets.filename(panel))["index"], "Changed archive")
    require(positions(a, corpus(a, 36)) == read("attrs-ranking"), "Diagnostic ranking changed")


def cache(a):
    for name in ["frame", "constraints", "window", "returns"]:
        run(name, "--verify", "--source", a.source)
    dated = [record(a.source, CACHE / "raw", r) for r in read("frame")["rows"]]
    require(dated == json.loads(a.dated.read_text()), "PR corpus changed")
    run("discussion", "--verify", "--source", a.source, "--raw", CACHE / "raw")
    for name in ("field_packet", "attrs_results"):
        run(name, "--source", a.source, "--dated", a.dated)
    stored(a)


def execute(a):
    checks = ["--verify", "--source", a.source]
    for name in ["capture", "discovery", "ordinary"]:
        run("probes", name, *checks, python=FORWARD)
    run("spot", *checks, python=FORWARD)
    for name in ["field_checks", "field_score", "attrs_results", "dispatch"]:
        more = ["--grade", "--dated", a.dated] if name == "attrs_results" else []
        run(name, *checks, *more, python=PUBLIC)
    with tempfile.TemporaryDirectory(prefix="m3m-recheck-") as tmp:
        packs = Path(tmp).resolve()
        for row in assignments().values():
            project = read_project(row["case"])
            pack(a.source / (project + ".git"), packs, row["parent"])
        origins = read("frame")["rows"]
        for i, t in TASKS.items():
            pack(a.source / (origins[i - 1]["project"] + ".git"), packs, t["parent"])
        cli = ["--cli", M3M / "target/debug/m3m", "--plugin", M3M / "plugins/m3m", "--cache", packs]
        run("landing", *checks, *cli, "--out", CACHE / "native", "--stores", BASE / "forward-stores")
        run("next_read", *checks, *cli, "--out", CACHE / "native")
        run("field_lookup", *checks, *cli, "--out", CACHE / "field")


def read_project(i):
    return json.loads((ROOT / "results/field-sample.json").read_text())[i - 1]["project"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", action="store_true", help="Use the local source and store caches")
    p.add_argument("--execute", action="store_true", help="Also run the frozen sandboxed tests on macOS")
    a = p.parse_args()
    a.source = BASE / "public"
    a.dated = CACHE / "dated.json"
    for name in ["voluntary", "measures", "field_summary", "report"]:
        run(name, "--verify")
    run("measures", "--ordinary", "--verify")
    subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_log*.py"],
        cwd=ROOT,
        check=True,
    )
    if a.cache or a.execute:
        cache(a)
    if a.execute:
        execute(a)
    print("Study checks passed. No model calls.", flush=True)


if __name__ == "__main__":
    main()
