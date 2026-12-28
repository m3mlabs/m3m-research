"""Test whether release material prevents reversing the Python implementation alone."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .design import ROOT
from .ranking import index
from .real import population
from .represent import sections
from .score import get, lines, table
from .survival import attempt, check_env, counts, schedule


def main(folder, out, original, workers):
    jobs = list(index(ROOT / "paper/test-schedule.jsonl").values())
    items = population()
    assert jobs == list(schedule(items))
    check_env(folder)
    out.mkdir(exist_ok=True, parents=True)

    def one(job):
        key = job["id"]
        past = items[key]
        now = items[job["reader"]]
        spec = past["spec"]
        code = "".join(sections(past).values())
        diff = spec["patch"] != code
        observations = []
        for stage, item, rev in [("then", past, job["landing"]), ("later", now, job["checkout"])]:
            name = key + "." + stage + ".json"
            strict = get(original / name)
            assert strict["rev"] == rev and strict["selected"] == spec["FAIL_TO_PASS"]
            old = counts(strict["selected"], strict["results"])
            if not diff:
                result = strict
                summary = old
            else:
                summary, result = attempt(item, rev, dict(spec, patch=code), folder, out / name)
            observations.append(
                (
                    dict(
                        **job,
                        point=stage,
                        changed=int(diff),
                        strict_eligible=old["eligible"],
                        strict_protected=old["protected"],
                        **summary,
                    ),
                    dict(id=key, point=stage, **result),
                )
            )
        return observations

    results = []
    with ThreadPoolExecutor(workers) as pool:
        for n, rows in enumerate(pool.map(one, jobs), 1):
            results.extend(rows)
            if n % 20 == 0:
                print(n, "done", flush=True)
    table(ROOT / "paper/python-survival.csv", [row for row, _ in results])
    lines(ROOT / "paper/python-reversals.jsonl", [record for _, record in results])
    for stage in ["then", "later"]:
        rows = [row for row, _ in results if row["point"] == stage]
        print(
            stage,
            len(rows),
            {
                k: sum(r[k] for r in rows)
                for k in ("changed", "pass_any", "reversed", "eligible", "initial_hit", "protected")
            },
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--original", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    main(args.envs.resolve(), args.out.resolve(), args.original.resolve(), args.workers)
