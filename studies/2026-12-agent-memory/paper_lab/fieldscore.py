"""Independent whole-file grading with identical selectors to the public repair panel."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.controls import judge, preflight

from .adjudicate import calibration, test
from .collect import write
from .design import ROOT
from .handoff import previous
from .real import envs, population, runtime
from .score import get, integrity


def verdict(directory, envroot, folder, entry, item):
    name = entry["id"]
    arms = entry["arms"] if entry["count"] else ["reset"]
    paths = [previous(folder / name / arm) for arm in arms]
    if not all(paths) or all((path / "verdict.json").exists() for path in paths):
        return
    args = runtime(item, envroot)
    before, controls = calibration(directory, name, item, args)
    if not before:
        raise ValueError("Not reproducible")
    for path in paths:
        if (path / "verdict.json").exists():
            continue
        integrity(path)
        response = get(path / "source.json")
        if response["invalid"]:
            raise ValueError("Unrecognized edits")
        if response["changes"]:
            after = test(args, item, complete_files=response["changes"])
        else:
            after = before
        grade = judge(item["spec"], before, after)
        write(
            path / "verdict.json",
            dict(
                id=name,
                calibration=controls,
                after=after,
                **grade,
                resolved=grade["status"] == "reproduced",
            ),
        )
    return name


def run(directory, envroot, folder, workers):
    for (label, version), venv in envs(envroot).items():
        if label == "fresh":
            expected = "7.4.4" if version == "3.9.25" else "8.3.3"
            assert preflight(venv.resolve(), expected) == version
    entries = [json.loads(x) for x in (ROOT / "paper/field.jsonl").read_text().splitlines()]
    items = population()

    def one(entry):
        return verdict(directory, envroot, folder, entry, items[entry["id"]])

    with ThreadPoolExecutor(workers) as pool:
        for key in pool.map(one, entries):
            if key:
                print(key, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--real", type=Path, required=True)
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--field", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    run(args.real.resolve(), args.envs.resolve(), args.field.resolve(), args.workers)
