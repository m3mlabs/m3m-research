"""Run the earlier behavioral checks without access to the reader’s worklog or memory."""

import argparse
import json
from pathlib import Path

from forward_lab.assess import evaluate, focused
from forward_lab.mechanism import CHAIN, PATH, REGULAR, change, check
from forward_lab.reader_archive import before, materialize
from native_lab.bundle import require

from .archive import assignments
from .callback import lifetime, toggle
from .frame import emit
from .packets import participants


def on_source(source, r, t):
    # Keep the submitted tests fixed. Vary only the historical traversal of
    # the second command, both in the submitted code and on a common reference.
    patch = materialize(source, r)
    parent = t["parent"]
    require([p for p in patch if p.startswith("src/")] == [PATH], "Check additional sources")
    repo = source / "click.git"
    raw = before(repo, parent, PATH)
    nested, n = change(raw, REGULAR, REGULAR[::-1])
    both, m = change(nested, CHAIN, CHAIN[::-1])
    require(n == m == 1 and both == before(repo, t["commit"], PATH), "Wrong reference")
    style, alternate = toggle(patch[PATH])
    original = check(source, parent, patch[PATH])
    toggled = check(source, parent, alternate)
    require(original["chained"] != toggled["chained"], "Chain toggle did not change outcome")
    require(all(original[x] == toggled[x] for x in ("nested", "cleanup")), "Unexpected second effect")
    tests = {}
    for name, code in dict(alternate=alternate, reference=both, nested_only=nested).items():
        tests[name] = focused(source, r, {**patch, PATH: code})
    return dict(
        style=style,
        submitted=original,
        toggled=toggled,
        tests=tests,
        lifetime=lifetime(source, parent, patch),
    )


def run(source, panel, progress):
    rows = participants(panel)
    tasks = assignments()
    probes = {}
    if progress:
        progress.mkdir(exist_ok=True)
    for r in sorted(rows, key=lambda r: r["id"]):
        task = tasks[r["case"]]
        key = r["id"]
        saved = progress / (key + ".json") if progress else None
        if saved and saved.is_file():
            probes[key] = json.loads(saved.read_text())
            continue
        print(key, r["case"], flush=True)
        result = evaluate(source, r, task)
        if panel in {"discovery", "ordinary"}:
            result["control"] = on_source(source, r, task)
        if saved:
            saved.write_text(json.dumps(result))
        probes[key] = result
    return probes


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", choices=("capture", "discovery", "ordinary"))
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    p.add_argument("--progress", type=Path)
    a = p.parse_args()
    require(not (a.verify and a.progress), "Verification must run fresh")
    results = run(a.source, a.panel, a.progress)
    if a.panel == "discovery":
        task = assignments()[20]
        emit(
            "lifetime-reference",
            {k: lifetime(a.source, task[k], {}) for k in ("parent", "commit")},
            a.verify,
        )
    emit(a.panel + "-checks", results, a.verify)
    print(len(results), "assessed")
