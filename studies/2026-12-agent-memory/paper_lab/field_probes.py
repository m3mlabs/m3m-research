"""Apply the two pre-existing supplementary probes unchanged to eligible submissions."""

import argparse
from pathlib import Path

from field_lab.history import git

from .adjudicate import identifier
from .collect import write
from .details import CHECKS, PRECISION, SCHEMA, probe, reference
from .effects import DEST, data, lines_of
from .handoff import previous
from .local import packets
from .real import population, runtime
from .repair import apply, parse
from .score import get, table
from .survival import check_env

SOURCE = {
    "field": "field",
    "strong": "strong",
    "local": "readers",
    "direct": "direct",
    "triage": "triage",
}


def obtain(row, name, parent, packet, item):
    folder = SOURCE[name]
    job, arm, copy = row["id"], row["arm"], row["copy"]
    if name == "field":
        path = previous(parent / "field" / job / arm)
        files = get(path / "source.json")["changes"]
        assert identifier(files) == row["patch"]
        return files
    raw = get(parent / "real" / folder / f"{job}.{copy}.{arm}.json")
    if not row["patch"]:
        assert row["status"] == "parse"
        return {}
    edits = parse(raw["visible"], packet["allowed"])
    assert identifier(edits) == row["patch"]
    return {
        k: apply(git(item["mirror"], "show", item["meta"]["base"] + ":" + k).decode(), values)
        for k, values in edits.items()
    }


def verify(job, observed, expected):
    if isinstance(observed, dict):
        return dict(status=observed["err"])
    if job == SCHEMA:
        return dict(
            status="returned",
            control=int(observed[0] == expected[0]),
            conflict=int(observed[1] == expected[1]),
        )
    assert job == PRECISION
    assert all(isinstance(items, list) and len(items) == 16 for items in observed)
    baseline = reference()
    return dict(
        status="returned",
        control=int(observed[0] == expected[0]),
        precision=sum(v == a for v, a in zip(observed[1], baseline)),
    )


def runner(parent, name):
    folder = parent / "extra"
    folder.mkdir(exist_ok=True)
    check_env(parent)
    items = population()
    selected = [r for r in data(name + "-repairs") if r["id"] in CHECKS]
    assert len(selected) == dict(field=2, local=12, direct=6, strong=6, triage=3)[name]
    pack = {} if name == "field" else packets(parent / "real")[0]
    out = []
    for job in sorted({r["id"] for r in selected}):
        inputs = runtime(items[job], parent)
        target = next(
            r["probe"]
            for r in lines_of("detail-probes")
            if r["id"] == job and r["condition"] == "accepted"
        )
        for row in selected:
            if row["id"] != job:
                continue
            files = obtain(row, name, parent, pack.get(job), items[job])
            entry = dict(
                panel=name,
                id=job,
                arm=row["arm"],
                copy=int(row["copy"]),
                patch=row["patch"],
                resolved=int(row["resolved"]),
            )
            if not files:
                out.append(dict(**entry, status="parse", variant="", check_1="", check_2=""))
                continue
            variant = identifier(files)
            pair = []
            for n in (1, 2):
                path = folder / f"{job}.{variant}.{n}.json"
                if not path.exists():
                    observed = probe(inputs, job, files, submission=True)
                    write(
                        path,
                        dict(
                            variant=variant,
                            outcome=identifier(observed),
                            checks=verify(job, observed, target),
                        ),
                    )
                rec = get(path)
                assert rec["variant"] == variant
                pair.append(rec)
            assert pair[0] == pair[1], (job, variant)
            out.append(
                dict(
                    **entry,
                    variant=variant,
                    check_1=pair[0]["outcome"],
                    check_2=pair[1]["outcome"],
                    **pair[0]["checks"],
                )
            )
    print(name, len(out), len({e["variant"] for e in out if e["variant"]}))
    table(DEST / (name + "-details.csv"), out)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--root", type=Path, required=True)
    args.add_argument("panel", choices=list(SOURCE))
    obj = args.parse_args()
    runner(obj.root.resolve(), obj.panel)
