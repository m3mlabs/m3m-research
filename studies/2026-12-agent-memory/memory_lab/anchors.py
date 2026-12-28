"""Hold a real writer's reason fixed and change only its inventory selection."""

from __future__ import annotations

import argparse
from contextlib import closing
from pathlib import Path

from .episodes import BY_NAME
from .measure import normalize
from .run import SEEDS, digest, filename, read, save
from .workspace import ROOT, Workspace

DOCUMENT = "records/OPS-92.txt"


def variants(mem, inventory):
    code = [s for s in mem["spans"] if s.partition(":")[0] == BY_NAME["legacy"].focus]
    assert len(code) == 1 and inventory.partition(":")[0] == DOCUMENT
    return {
        mode: dict(spans=spans, reason=mem["reason"])
        for mode, spans in [("code", code), ("both", code + [inventory])]
    }


def observe(ep, mem, binary, path):
    with closing(Workspace(ep, "reader", binary, [mem])) as ws:
        _, hook = ws.tool("read", dict(path=path))
        return dict(
            head=ws.initial_head,
            startup_warning="open drift" in ws.session_start,
            delivered=normalize(mem["reason"]) in normalize(hook),
            broken="(broken)" in hook,
            drift=ws.m3m("drift", "--all", check=True)[1] != "no mems raised",
        )


def check(pilot, binary):
    if read(pilot / "manifest.json")["binary"] != digest([binary]):
        raise ValueError("Use the original engine")
    writers = {}
    for i in range(len(SEEDS)):
        mems = read(pilot / filename("legacy", "writer", i))["memories"]
        if mems:
            assert len(mems) == 1
            writers[i] = mems[0]
    inventories = {s for m in writers.values() for s in m["spans"] if s.partition(":")[0] == DOCUMENT}
    if len(inventories) != 1 or not writers:
        raise ValueError("This check requires one observed inventory selection")
    inventory = next(iter(inventories))
    findings = []
    for i, m in writers.items():
        for label, mem in variants(m, inventory).items():
            for case in ("legacy", "upgrade"):
                ep = BY_NAME[case]
                reader = read(pilot / filename(case, "actual", i))
                for path in [ep.focus, DOCUMENT]:
                    result = observe(ep, mem, binary, path)
                    assert result.pop("head") == reader["initial_head"]
                    unchanged = sorted(m["spans"]) == sorted(mem["spans"])
                    if unchanged:
                        assert result["startup_warning"] == ("open drift" in reader["session_start"])
                    findings.append(
                        dict(
                            block=i + 1,
                            source=label,
                            original=unchanged,
                            case=case,
                            first_read=path,
                            **result,
                        )
                    )
    return dict(inventory=inventory, observations=findings)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pilot", type=Path, default=ROOT / "results/pilot")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--out", type=Path, default=ROOT / "results/anchors.json")
    args = p.parse_args()
    results = check(args.pilot, args.binary)
    save(args.out, results)
    print(len(results["observations"]), "independent first reads")


if __name__ == "__main__":
    main()
