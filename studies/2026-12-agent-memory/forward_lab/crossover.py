"""Diagnostic after the primary freeze. Complete the invited writer pairs only.

Swap clients on *every* change, keeping the original prompt and background.
The original 36 invited reviews and all their scores remain frozen. The only
outcome here is a new or revised explanation still saved at the end. The
follow-up is separate from the reader study, not an extra source of notes.
"""

import json
import shutil
from random import Random

from field_lab.history import digest
from native_lab.bundle import read, require, write

from .archive import OUT, load, reduced
from .freeze import log
from .metrics import writer_summary
from .setup import ROOT, sample, store_digest
from .write import base, collect, common, folder, version

ARCHIVE = "forward-crossover.zip"


def assignments(rows):
    other = {"sonnet": "sol", "sol": "sonnet"}
    jobs = [(r["case"], other[r["model"]], "asked") for r in rows if r["arm"] == "asked"]
    require(len(jobs) == len(sample()) and {c for c, _, _ in jobs} == set(sample()), "Check crossover")
    Random(613795).shuffle(jobs)
    return list(enumerate(jobs, 1))


def gather(out, rows):
    records = []
    for _, (i, _, arm) in assignments(rows):
        path = folder(out, i, arm)
        row = json.loads((path / "result.json").read_text())
        require(row["saved"] == store_digest(path / "saved"), "Different final state")
        row["events"] = log(path / "saved")[20:]
        records.append(reduced(row))
    return records


def check(primary, extra):
    originals = {r["case"]: r for r in primary if r["arm"] == "asked"}
    clients = {r["model"]: r["fingerprint"] for r in originals.values()}
    for (k, (i, model, arm)), r in zip(assignments(primary), extra, strict=True):
        require(
            (k, i, model, arm) == tuple(r[s] for s in ("order", "case", "model", "arm")),
            "Assignment mismatch",
        )
        fp = r["fingerprint"].copy()
        require(
            fp.pop("forward_lab/crossover.py")
            == digest((ROOT / "forward_lab/crossover.py").read_bytes()),
            "Changed collector",
        )
        require(fp == clients[model], "Check client version")
        require(
            all(originals[i][key] == r[key] for key in ["snapshot", "prompt", "initial", "prior"]),
            "Unmatched pair",
        )
        require(
            r["unchanged"] and not r["overage"] and not r["warnings"] and r["output"] > 0,
            "Review session",
        )
        state = {m["id"]: m["reason"] for m in r["initial"]}
        for e in r["events"]:
            if e["retired"] or e["tier"] != "proposed":
                state.pop(e["id"], None)
            else:
                state[e["id"]] = e["reason"]
        require(state == {m["id"]: m["reason"] for m in r["after"]}, "Check event replay")
    return list(originals.values()) + extra


def comparison(combined):
    # Return direction in explicit client names, with no switch of condition.
    pair = {}
    for r in combined:
        bucket = pair.setdefault(r["case"], {})
        require(r["model"] not in bucket, "Duplicate client")
        bucket[r["model"]] = writer_summary(r)["statements"] > 0
    require(all(set(p) == {"sol", "sonnet"} for p in pair.values()), "Incomplete crossover")
    return dict(
        sol_only=sum(p["sol"] and not p["sonnet"] for p in pair.values()),
        sonnet_only=sum(p["sonnet"] and not p["sol"] for p in pair.values()),
        both=sum(all(p.values()) for p in pair.values()),
        neither=sum(not any(p.values()) for p in pair.values()),
    )


def load_pairs(out=OUT):
    return check(load(out), read(out / ARCHIVE)["rows"])


def main():
    p = common()
    p.add_argument("--model", choices=("sol", "sonnet"))
    p.add_argument("--archive", action="store_true")
    a = p.parse_args()
    primary = load()
    raw = a.out
    a.out = raw / "crossover"
    if a.archive:
        rows = gather(a.out, primary)
        check(primary, rows)
        write(OUT / ARCHIVE, dict(rows=rows))
        print(comparison(load_pairs()))
        return
    if not a.model:
        p.error("Select --model or --archive")
    fp = version(a, a.model)
    expected = next(r["fingerprint"] for r in primary if r.get("model") == a.model)
    require(fp == expected, "Version changed since primary sessions")
    fp["forward_lab/crossover.py"] = digest((ROOT / "forward_lab/crossover.py").read_bytes())
    for k, job in assignments(primary):
        if job[1] != a.model:
            continue
        target = base(a.out, job[0])
        if not target.exists():
            shutil.copytree(base(raw, job[0]), target)
        require(store_digest(target) == store_digest(base(raw, job[0])), "Prior differs")
        collect(a, k, job, fp)


if __name__ == "__main__":
    main()
