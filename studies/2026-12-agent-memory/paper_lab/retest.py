"""Record repeated controls for every discrepancy before scoring the public attempts."""

import argparse
import json
from pathlib import Path

from .adjudicate import calibration
from .real import population, runtime


def retest(folder, envs):
    jobs = population()
    (folder / "rechecks").mkdir(exist_ok=True)
    controls = list(map(json.loads, (folder / "controls.jsonl").read_text().splitlines()))
    assert set(jobs) == {t["id"] for t in controls}
    for t in controls:
        if t["status"] == "reproduced":
            continue
        k = t["id"]
        _, outcomes = calibration(folder, k, jobs[k], runtime(jobs[k], envs))
        print(k, outcomes, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--envs", type=Path, required=True)
    args = p.parse_args()
    retest(args.out.resolve(), args.envs.resolve())
