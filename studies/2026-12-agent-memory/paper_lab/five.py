"""Restricted code interventions on the complete set of discordant native repairs."""

import argparse
from pathlib import Path

from .adjudicate import identifier, test
from .collect import write
from .effects import DEST, data
from .handoff import previous
from .patch_records import controls
from .real import population, runtime
from .recheck import outcome
from .score import get, integrity, lines, table
from .survival import check_env

H = "hypothesisworks__hypothesis-"
X = "pydata__xarray-"
HYP = "hypothesis-python/src/hypothesis/"
SWAPS = {
    (H + "2420", "reset"): (
        "propagate",
        HYP + "core.py",
        350,
        356,
        "except UnsatisfiedAssumption:",
        "",
    ),
    (H + "2515", "reset"): (
        "sequence",
        HYP + "strategies/_internal/core.py",
        694,
        694,
        "elements.__module__",
        '            return "sampled_from(%s)" % (nicerepr(list(values)),)',
    ),
    (H + "3088", "inherited"): (
        "ordinary_proxy",
        HYP + "core.py",
        560,
        560,
        "except_self=True",
        "            @proxies(self.test)",
    ),
    (H + "3186", "inherited"): (
        "failures_only",
        HYP + "stateful.py",
        375,
        379,
        "if output is not None:",
        """            try:
                result = invar.function(self)
            except BaseException:
                if output is not None:
                    output(f"state.{invar.function.__name__}()")
                raise""",
    ),
    (H + "3186", "reset"): (
        "all_invoked",
        HYP + "stateful.py",
        374,
        381,
        "try:",
        """            if print_steps:
                report(f"state.{invar.function.__name__}()")
            result = invar.function(self)""",
    ),
    (X + "3649", "inherited"): (
        "always_depth",
        "xarray/core/combine.py",
        676,
        682,
        "if fill_value is None:",
        "        _check_dimension_depth_tile_ids(combined_ids)",
    ),
    (X + "3649", "reset"): (
        "strict_none",
        "xarray/core/combine.py",
        676,
        679,
        "Only check that tile IDs",
        """        if fill_value is None:
            _check_shape_tile_ids(combined_ids)
        else:
            _check_dimension_depth_tile_ids(combined_ids)""",
    ),
}


def selectors(result):
    return sorted(k for k, v in result["outcomes"].items() if v == "failed")


def execute(key, arm, item, candidate, args, folder):
    signature = identifier(candidate)
    proofs = []
    for attempt in (1, 2):
        destination = folder / f"{key}.{arm}.{attempt}.json"
        if not destination.exists():
            result = test(args, item, complete_files=candidate)
            write(destination, dict(variant=signature, result=result))
        recorded = get(destination)
        assert recorded["variant"] == signature
        proofs.append(recorded["result"])
    return proofs


def run(parent):
    folder = parent / "swaps"
    folder.mkdir(exist_ok=True)
    check_env(parent)
    items = population()
    diffs = {row["id"]: int(row["delta"]) for row in data("field-chain-jobs") if int(row["delta"])}
    assert set(diffs) == {k for k, a in SWAPS}
    observations = {(r["id"], r["arm"]): r for r in data("field-repairs")}
    rows = []
    receipts = []
    for job in sorted(diffs):
        item = items[job]
        args = runtime(item, parent)
        before, _ = controls(parent / "real", item)
        assert before and before["outcomes"]
        variants = {}
        failures = {}
        for arm in ("reset", "inherited"):
            receipt = observations[job, arm]
            path = previous(parent / "field" / job / arm)
            integrity(path)
            changes = get(path / "source.json")["changes"]
            assert identifier(changes) == receipt["patch"]
            result = get(path / "verdict.json")["after"]
            lost = selectors(result)
            assert not set(lost) - set(selectors(before))
            failures[arm] = lost
            if (job, arm) in SWAPS:
                label, name, start, end, first, addition = SWAPS[job, arm]
                source = changes[name].splitlines(keepends=True)
                assert first in source[start - 1], (job, arm, start)
                updated = (
                    "".join(source[: start - 1])
                    + (addition + "\n" if addition else "")
                    + "".join(source[end:])
                )
                assert updated != changes[name]
                candidate = changes | {name: updated}
                variants[arm] = (label, candidate)
        for arm in ("reset", "inherited"):
            rec = observations[job, arm]
            original = int(rec["resolved"])
            matched = {}
            proof = dict(id=job, arm=arm, original=failures[arm], patch=rec["patch"])
            if arm in variants:
                label, candidate = variants[arm]
                proofs = execute(job, arm, item, candidate, args, folder)
                pair = [outcome(item["spec"], before, p) for p in proofs]
                assert pair[0] == pair[1] and proofs[0].get("outcomes") == proofs[1].get("outcomes")
                trial = pair[0]
                lost = selectors(proofs[0]) if "outcomes" in proofs[0] else None
                other = "reset" if arm == "inherited" else "inherited"
                proof.update(trial=lost, trial_digests=[identifier(p) for p in proofs])
                matched = dict(
                    variation=label,
                    variant=identifier(candidate),
                    trial_status=trial["status"],
                    trial_grade=int(trial["resolved"]),
                    changed=int(original != trial["resolved"]),
                    other_errors=int(lost == failures[other]),
                    original_losses=trial.get("lost"),
                    missing=trial.get("missing"),
                    newly_passed=trial.get("flipped"),
                    total=len(proofs[0].get("outcomes", {})),
                )
                print(
                    job,
                    arm,
                    label,
                    original,
                    int(trial["resolved"]),
                    matched["other_errors"],
                    flush=True,
                )
            receipts.append(proof)
            rows.append(
                dict(
                    id=job,
                    arm=arm,
                    patch=rec["patch"],
                    grade=original,
                    unresolved=len(failures[arm]),
                    **matched,
                )
            )
    table(DEST / "field-swaps.csv", rows)
    lines(DEST / "field-swaps.jsonl", receipts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    run(parser.parse_args().root.resolve())
