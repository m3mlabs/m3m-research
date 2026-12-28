"""Revisit one historical pointer at a time, even when no file returned it."""

import argparse
import tempfile
from collections import defaultdict
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.citation_frame import sha
from review.move_sample import BINARY
from review.neighbor_plan import jobs, validate
from review.slate_design import signature
from review.verify import PAPER, records

from .collect import sha as digest
from .collect import write
from .neighbor_inputs import folder, identity
from .neighborhood import cli_call, dated, save
from .projected import admissible
from .projected_review import Workspace
from .score import get, lines


def side(r):
    return dict(
        path=identity(r["path"]),
        basis=sha(r["basis"]),
        state=r["resolution"],
        different=r["drifted"],
        cause=r.get("cause"),
        candidate=bool(r.get("candidate")),
        files=len(r.get("files", [])),
        lines=len(r.get("lines", [])),
        relocated=r.get("refound"),
    )


def by_identity(w, cli, known, at):
    (reason,) = known
    pos, record, sides = known[reason]
    r = cli_call(w, cli, "show", record, "--at", at)
    assert r["id"] == record and r["reason"] == reason and r["tier"] == "confirmed"
    assert len(r["sides"]) == sides
    return [side(z) for z in r["sides"]]


def experiment(mirror, cli, name, names, src, tests):
    with tempfile.TemporaryDirectory(prefix="study-one-record-") as temp:
        space = Workspace(Path(temp).resolve(), mirror)
        known = {}
        rec = save(space, cli, name, src, names, known)
        order = [(src["task"]["rev"], src["task"]["rev"])]
        order.extend((q["rev"], q["parent"]) for q in tests)
        checks = []
        for key, rev in order:
            tree = dated(space, rev)
            checks.append(
                dict(
                    id=key,
                    at=rev,
                    tree=tree,
                    sides=by_identity(space, cli, known, rev) if known else [],
                )
            )
        return dict(
            project=name,
            rev=src["task"]["rev"],
            pos=src["task"]["i"],
            binary=BINARY,
            inputs=signature(src),
            registration=rec,
            checks=checks,
        )


def run(root, cli, test):
    assert digest(cli) == BINARY
    repos = {p: r.resolve() for p, r, t in repositories(RAW)}
    plans = iter(records("neighbor-plan"))
    full = []
    for ix, job in enumerate(jobs(), 1):
        project = job[0]["project"]
        dest = folder(root, project)
        record = get(dest / "inputs.json")
        plan = next(plans)
        assert record["plan"] == plan
        validate(plan, job)
        names = {int(k): v for k, v in record["names"].items()}
        assert all(
            admissible(name) and identity(name) == job[1]["paths"][p] for p, name in names.items()
        )
        slots = {r["task"]["i"]: r for r in plan["rows"]}
        grouped = defaultdict(list)
        for i, s in sorted(job[2].items()):
            assert s["old"] < i
            grouped[s["old"]].append(slots[i]["task"])
        for k, items in sorted(grouped.items()):
            src = slots[k]
            file = dest / "dated-record" / (src["task"]["rev"] + ".json")
            if not test:
                file.parent.mkdir(exist_ok=True)
            if not file.exists() or test:
                row = experiment(repos[project], cli, project, names, src, items)
                if not test:
                    write(file, row)
            else:
                row = get(file)
            assert row["inputs"] == signature(src)
            full.append(row)
            if test and len(full) == 12:
                print("Completed 12 isolated registration checks.")
                return
        print("Completed", ix, "of 45 projects,", len(full), "registrations", flush=True)
    assert not list(plans) and sum(len(r["checks"]) - 1 for r in full) == 986
    lines(PAPER / "record-state.jsonl", full)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--test", action="store_true")
    a = p.parse_args()
    run(a.root.resolve(), a.cli.resolve(), a.test)
