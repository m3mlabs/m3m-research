"""Release test-level results for the public repairs, without user text or project code."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from .collect import sha
from .effects import DEST, data
from .handoff import previous
from .packets import tag
from .real import population
from .recheck import post_path, repeat_path
from .score import get, lines
from .ticket_grade import result

BASE = ["local", "direct", "strong", "triage", "field"]
ALL = BASE + ["replication", "ticket"]
SYMBOL = dict(passed="p", failed="f", skipped="s", expected="x", unavailable="u")


def original(folder, k, trials):
    for r in trials:
        i = int(r["attempt"])
        f = (
            (folder / "proof" / (k + ".json"))
            if i == 0
            else folder / "rechecks" / f"{k}.{i - 1}.json"
        )
        assert sha(f) == r["checksum"]
        v = get(f)
        assert v["verdict"]["status"] == r["status"]
        yield dict(attempt=i, checksum=sha(f), before=v["before"], after=v["after"])


def private(parent, panel, k, record):
    folder = parent / "real"
    sig = record["patch"]
    if panel in ("ticket", "unmarked"):
        first, second = [result(parent, k, sig, i, panel) for i in (1, 2)]
        assert sha(first) == record["test1"] and sha(second) == record["test2"]
        return [get(f)["raw"] for f in (first, second)], (sha(first), sha(second))
    if panel == "field":
        trial = previous(parent / "field" / k / (record["reuse"] or record["arm"]))
        raw = get(trial / "verdict.json")["after"]
    else:
        raw = get(post_path(folder, k, sig))
    assert tag(json.dumps(raw, sort_keys=True)) == record["first_hash"]
    again = repeat_path(folder, k, sig, panel == "field")
    assert sha(again) == record["repeat_hash"]
    later = get(again)
    assert later["id"] == k and later["patch"] == sig
    return [raw, later["after"]], (record["first_hash"], sha(again))


def encode(names, row):
    assert set(row) <= {"exit", "outcomes", "code", "error", "detail"}
    base = {k: v for k, v in row.items() if k in {"exit", "code", "error"}}
    if "outcomes" in row:
        states = row["outcomes"]
        assert set(states) <= set(names)
        base["states"] = "".join(SYMBOL[states[q]] if q in states else "-" for q in names)
    else:
        assert row.get("error")
    return base


def per_job(parent, item, trials, assignments):
    t = item["meta"]
    k = t["id"]
    labels = item["spec"]
    fails = set(labels["FAIL_TO_PASS"])
    stays = set(labels["PASS_TO_PASS"])
    assert fails and stays and fails.isdisjoint(stays)
    refs = list(original(parent / "real", k, trials))
    outcomes = {}
    names = fails | stays
    for spec in refs:
        for stage in ("before", "after"):
            names.update(spec[stage].get("outcomes", {}))
    for panel, r in assignments:
        if not r["patch"]:
            assert r["status"] in {"parse", "invalid", "empty"}
            continue
        key = (r["patch"],) + (
            (r["test1"], r["test2"])
            if panel in ("ticket", "unmarked")
            else (r["first_hash"], r["repeat_hash"])
        )
        if key in outcomes:
            continue
        runs, signature = private(parent, panel, k, r)
        assert key[1:] == signature
        for trial in runs:
            names.update(trial.get("outcomes", {}))
        outcomes[key] = runs
    # Order by content ID rather than first appearance in any particular arm.
    ids = sorted((tag(k + "\0" + q), q) for q in names)
    keys = [q for _, q in ids]
    assert len({h for h, _ in ids}) == len(keys)
    for raw in refs:
        for stage in ("before", "after"):
            raw[stage] = encode(keys, raw[stage])
    jobs = [
        dict(patch=sig, first=a, second=b, trials=[encode(keys, y) for y in values])
        for (sig, a, b), values in sorted(outcomes.items())
    ]
    return dict(
        id=k,
        base=t["base"],
        interpreter=item["environment"][1],
        names=[h for h, _ in ids],
        roles="".join("T" if q in fails else "R" if q in stays else "-" for q in keys),
        calibration=refs,
        submissions=jobs,
    )


def main(parent, pilot):
    cases = population()
    controls = defaultdict(list)
    jobs = defaultdict(list)
    for r in data("public-controls"):
        controls[r["id"]].append(r)
    for p in BASE if pilot else ALL:
        for r in data(p + "-repairs"):
            jobs[r["id"]].append((p, r))
    assert jobs.keys() == controls.keys() == cases.keys()
    out = []
    for k in sorted(cases):
        out.append(per_job(parent, cases[k], controls[k], jobs[k]))
    n = sum(len(r["submissions"]) for r in out)
    print(len(out), "tasks", sum(len(r["names"]) for r in out), "test IDs", n, "submission records")
    lines((parent if pilot else DEST) / "test-evidence.jsonl", out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--pilot", action="store_true")
    args = cli.parse_args()
    if not __debug__:
        raise SystemExit("Integrity checks required")
    main(args.root.resolve(), args.pilot)
