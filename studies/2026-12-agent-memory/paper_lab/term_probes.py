"""Perturb only the public identifiers supplied by current discussions, plus a suggested default."""

import argparse
from pathlib import Path

from field_lab.history import digest
from replay_lab.controls import judge

from .adjudicate import test
from .effects import DEST, lines_of
from .interface_checks import candidate
from .real import population, runtime
from .score import get, lines
from .survival import check_env, labels


def cohort():
    audit = {q["id"]: q["matched"] for q in lines_of("interface-history")}
    found = []
    for r in lines_of("term-leads"):
        k = r["id"]
        if k in audit:
            found.append(r["number"])
            names = [a for a in audit[k] if digest(a.lower().encode()) == r["word_sha"]]
            assert len(names) == (0 if r["number"] == 19 else 1)
            if names:
                yield k, names, r["number"]
    assert found == [7, 8, 9, 18, 19]


def alternative(item):
    spec = item["spec"]
    raw = spec["patch"]
    before = "allow_additional_props: bool = True"
    after = "allow_additional_props: bool = False"
    assert raw.count(before) == 1
    replacement = raw.replace(before, after)
    return dict(item, spec=dict(spec, patch=replacement))


def run(folder, real):
    items = population()
    check_env(folder)
    trials = []
    for k, names, index in cohort():
        case = items[k]
        args = runtime(case, folder)
        spec = case["spec"]
        proof = get(real / "proof" / (k + ".json"))
        assert judge(spec, proof["before"], proof["after"])["status"] == "reproduced"
        good = labels(proof["after"], "passed")
        required = set(spec["FAIL_TO_PASS"])
        protected = set(spec["PASS_TO_PASS"])
        for state in ["production", "joint"] + (["default"] if index == 7 else []):
            for attempt in range(2):
                if state == "default":
                    post = test(args, alternative(case), reference=True)
                    count = None
                else:
                    count, post = candidate(case, args, names, state == "joint")
                result = judge(spec, proof["before"], post)
                lost = good - labels(post, "passed")
                errors = labels(post, "failed")
                result.update(
                    changed_required=sorted(required & errors),
                    changed_protected=sorted(protected & errors),
                    other=sorted(lost - (required | protected)),
                )
                trials.append(
                    dict(
                        id=k,
                        number=index,
                        words=names,
                        replacements=count,
                        trial=attempt,
                        state=state,
                        verdict=result,
                        record=post,
                    )
                )
                print(
                    index,
                    state,
                    attempt,
                    result["status"],
                    len(result["changed_required"]),
                    len(result["changed_protected"]),
                    len(result["other"]),
                    flush=True,
                )
    assert len(trials) == 18
    lines(DEST / "term-tests.jsonl", trials)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--real", type=Path, required=True)
    args = p.parse_args()
    run(args.envs.resolve(), args.real.resolve())
