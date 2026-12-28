"""Did the tests left by the Click readers protect the second decision?"""

import argparse
import json
from pathlib import Path

from field_lab.history import show
from native_lab.bundle import require

from .archive import OUT
from .assess import focused
from .extension import tasks
from .mechanism import CHAIN, PATH, REGULAR, change, check, flip
from .reader_archive import before, load_later, materialize
from .setup import sample
from .wording_archive import load_wording

TESTS = "tests/test_shell_completion.py"


def timeline(source, t):
    repo = source / "click.git"
    start = sample()[20]["commit"]
    parent = show(repo, "rev-parse", start + "^1")
    revs = show(repo, "rev-list", "--first-parent", "--reverse", parent + ".." + t["commit"])
    previous = None
    cases = []
    for i, rev in enumerate([parent] + revs.splitlines()):
        if previous:
            require(previous == show(repo, "rev-parse", rev + "^1"), "Different timeline")
        result = check(source, rev, before(repo, rev, PATH))
        cases.append(
            dict(
                step=i - 1,
                commit=rev,
                date=show(repo, "show", "-s", "--format=%cs", rev),
                file=show(repo, "rev-parse", rev + ":" + PATH),
                tests=show(repo, "rev-parse", rev + ":" + TESTS),
                **result,
            )
        )
        previous = rev
    require(cases[1]["commit"] == start and cases[-2]["commit"] == t["parent"], "Wrong anchors")
    return cases


def protection(source, t):
    """Use each unmodified test contribution across implementations.

    1. Submitted code and a one-choice intervention in that submission.
    2. Historical parent, nesting only, chain only, both (the shipped code).
    Only altered test functions count. Require successful collection.
    """
    repo = source / "click.git"
    parent = t["parent"]
    raw = before(repo, parent, PATH)
    nested, first = change(raw, REGULAR, REGULAR[::-1])
    chain, second = change(raw, CHAIN, CHAIN[::-1])
    both, last = change(nested, CHAIN, CHAIN[::-1])
    require(first == second == last == 1 and both == before(repo, t["commit"], PATH), "Unknown changes")
    for row in load_later() + load_wording():
        if row["case"] != 20:
            continue
        patch = materialize(source, row)
        require(set(patch) == {PATH, TESTS}, "Inspect changed scope")
        _, toggled = flip(patch[PATH])
        results = {}
        targets = None
        for variant, body in dict(
            submitted=patch[PATH], toggled=toggled, parent=raw, nested=nested, chain=chain, both=both
        ).items():
            observations = focused(source, row, {**patch, PATH: body})
            require(len(observations) == 1, "Unexpected test set")
            changed = observations[0]
            if targets is None:
                targets = changed["targets"]
            require(targets == changed["targets"], "Different test set")
            require(
                changed["exit"] in (0, 1)
                and all(e.startswith("FAILED ") for e in changed["failures"])
                and bool(changed["exit"]) == bool(changed["failures"]),
                "Inconclusive execution",
            )
            results[variant] = dict(summary=changed["summary"], failures=changed["failures"])
        require(not results["submitted"]["failures"], "Unexpected failure on submitted source")
        yield row["id"], dict(targets=targets, **results)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    t = next(t for t in tasks() if t["case"] == 20)
    history = timeline(args.source, t)
    print("Checked revisions", len(history), flush=True)
    tests = dict(protection(args.source, t))
    path = OUT / "forward-regressions.json"
    audit = dict(timeline=history, proposals=tests)
    if args.verify:
        require(json.loads(path.read_text()) == audit, "Changed regression coverage")
    else:
        path.write_text(json.dumps(audit, indent=2, sort_keys=True) + "\n")
    for name in ("submitted", "toggled", "parent", "nested", "chain", "both"):
        print(name, sum(bool(r[name]["failures"]) for r in tests.values()), "failures in", len(tests))


if __name__ == "__main__":
    main()
