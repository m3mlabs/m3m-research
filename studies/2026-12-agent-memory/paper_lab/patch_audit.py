"""Account for every discordant P+ pair. Test specified, local alternatives."""

import argparse
from collections import defaultdict
from pathlib import Path

from .adjudicate import identifier, test
from .collect import write
from .effects import DEST, data
from .local import packets
from .packets import tag
from .patch_changes import alter, change
from .patch_records import controls
from .real import population, runtime
from .recheck import outcome, post_path
from .repair import parse
from .score import get, lines, table
from .survival import check_env


def interactions(n, arm, txt):
    previous = dict(alter(n, arm, txt))
    if n == 10:
        old = "            if not isinstance(e, Piecewise):\n                e = piecewise_fold(e)"
        new = "            e = piecewise_fold(e)"
        yield "first", change(txt, old, new)
        yield "first_then_last", change(previous["refold"], old, new)
    if n == 11:
        old = "            if i == j and self[i, j].is_extended_real is False:\n                return False\n"
        yield "no_guard", change(txt, old, "")
        yield "no_guard_adjoint", change(previous["adjoint"], old, "")
    if n == 19:
        name, both = next(alter(n, arm, previous["signed_candidates"]))
        assert name == "recursive"
        yield "recursive_limited", both


def experiments(folder, second=False):
    pack, _ = packets(folder)
    by = defaultdict(dict)
    for row in data("strong-repairs"):
        by[row["id"]][row["arm"]] = row
    discord = [k for k, v in by.items() if len({r["resolved"] for r in v.values()}) > 1]
    judgments = (DEST / "patch-reasons.tsv").read_text().splitlines()
    assert len(discord) == len(judgments) == 21
    if second:
        passed = {v["id"] for v in data("patch-tests") if v["resolved"] == "1"}
        assert [n for n, k in enumerate(discord, 1) if k not in passed] == [10, 11, 19]
    transform = interactions if second else alter
    for n, k in enumerate(discord, 1):
        if second and n not in {10, 11, 19}:
            continue
        seq, num, _, _ = judgments[n - 1].split("\t")
        assert int(seq) == n and k.endswith("-" + num)
        seen = set()
        trials = []
        for arm in ("archive", "summary", "source"):
            r = by[k][arm]
            if r["resolved"] == "1" or r["patch"] in seen:
                continue
            raw = get(folder / "strong" / f"{k}.0.{arm}.json")
            visible = raw["visible"]
            assert tag(visible) == r["response"]
            seen.add(r["patch"])
            allowed = pack[k]["allowed"]
            if r["patch"]:
                base = parse(visible, allowed)
                assert identifier(base) == r["patch"]
                loc = get(folder / "locations" / "strong" / (k + "." + r["patch"] + ".json"))
                loc.pop("locations", None)
                assert loc == get(post_path(folder, k, r["patch"]))
            else:
                assert r["status"] == "parse"
                base = {}
            for label, text in transform(n, arm, visible):
                changes = parse(text, allowed)
                sig = identifier(changes)
                assert sig != r["patch"]
                trials.append(
                    (
                        dict(
                            id=k,
                            number=n,
                            arm=arm,
                            patch=r["patch"],
                            response=r["response"],
                            variation=label,
                            variant=sig,
                        ),
                        changes,
                    )
                )
        assert seen and len(trials) >= len(seen)
        yield k, trials


def run(parent, plan, second=False):
    folder = parent / "real"
    results = parent / "countered"
    queue = list(experiments(folder, second))
    cells = [r for k, p in queue for r, _ in p]
    stem = "interaction" if second else "patch"
    assert len(cells) == (5 if second else 27)
    assert len({(r["id"], r["arm"], r["variation"]) for r in cells}) == len(cells)
    target = DEST / f"{stem}-trials.jsonl"
    if not plan:
        assert target.exists()
    lines(target, cells)
    print(len(queue), "jobs", len(cells), "edits")
    if plan:
        return
    results.mkdir(exist_ok=True)
    check_env(parent)
    items = population()
    scores = []
    for k, trials in queue:
        item = items[k]
        args = runtime(item, parent)
        before, _ = controls(folder, item)
        assert before
        for row, edits in trials:
            for i in [1, 2]:
                path = results / f"{k}.{row['variant']}.{i}.json"
                if not path.exists():
                    write(path, test(args, item, edits))
                raw = get(path)
                decision = outcome(item["spec"], before, raw)
                scores.append(
                    dict(
                        **row,
                        trial=i,
                        status=decision["status"],
                        resolved=int(decision["resolved"]),
                        error=decision.get("error", ""),
                        total=len(raw.get("outcomes", {})),
                        flipped=decision.get("flipped"),
                        lost=decision.get("lost"),
                        missing=decision.get("missing"),
                        test_hash=identifier(raw),
                    )
                )
            print(k, row["arm"], row["variation"], [r["status"] for r in scores[-2:]], flush=True)
    table(DEST / f"{stem}-tests.csv", scores)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["plan", "test"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--second", action="store_true")
    args = p.parse_args()
    run(args.root.resolve(), args.phase == "plan", args.second)
