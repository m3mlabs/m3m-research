"""Record the pytest failure sites for qualitative disagreement review in private."""

import argparse
from pathlib import Path

from .adjudicate import DIAGNOSTIC, identifier, test
from .collect import write
from .effects import data
from .local import packets
from .real import population, runtime
from .recheck import post_path
from .repair import parse
from .score import get
from .survival import check_env


def inspect(root, panel):
    assert "c.message" in DIAGNOSTIC and "locations=locations" in DIAGNOSTIC
    compile(DIAGNOSTIC, "diagnostic", "exec")
    check_env(root)
    folder = root / "real"
    reports = folder / "locations" / panel
    reports.mkdir(exist_ok=True, parents=True)
    members, _ = packets(folder)
    items = population()
    all_cells = data(panel + "-repairs")
    passed = {x["id"] for x in all_cells if x["resolved"] == "1"}
    seen = set()
    for r in all_cells:
        k, arm, sig = r["id"], r["arm"], r["patch"]
        if k not in passed or r["resolved"] == "1" or not sig or (k, sig) in seen:
            continue
        seen.add((k, sig))
        f = reports / (k + "." + sig + ".json")
        if not f.exists():
            raw = get(folder / panel / f"{k}.0.{arm}.json")
            edits = parse(raw["visible"], members[k]["allowed"])
            assert identifier(edits) == sig
            out = test(runtime(items[k], root), items[k], edits, explain=True)
            write(f, out)
        out = get(f)
        sites = out.pop("locations", {})
        orig = get(post_path(folder, k, sig))
        print(k, arm, len(sites), out == orig, flush=True)
    print("Unique failure probes", len(seen))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", choices=["strong", "triage"])
    p.add_argument("--root", required=True, type=Path)
    a = p.parse_args()
    inspect(a.root.resolve(), a.panel)
