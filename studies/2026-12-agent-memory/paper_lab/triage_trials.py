"""Test the variation schedule in triage-interventions.md on copies only."""

import argparse
from pathlib import Path

from field_lab.history import git

from .adjudicate import identifier, test
from .choice_checks import checks
from .collect import write
from .effects import DEST, data, lines_of
from .local import packets
from .packets import tag
from .patch_records import controls
from .real import population, runtime
from .recheck import outcome, post_path
from .repair import apply, parse
from .score import get, lines
from .survival import check_env
from .triage_changes import GAINS, variations


def schedule(parent):
    folder = parent / "real"
    pack, _ = packets(folder)
    members = {(r["id"], r["arm"]): r for r in data("triage-repairs")}
    for r in data("strong-repairs"):
        if r["arm"] == "archive":
            members[r["id"], "earlier"] = r
    partial = {
        (int(r["number"]), r["side"])
        for r in data("choices-study")
        if r["trial1"] == "pass" and r["resolved"] == "0"
    }
    assert len(partial) == 6 and set(i for i, _ in partial) == {7, 42}
    old = {(r["id"], r["variant"]) for r in lines_of("patch-trials")}
    for member in data("thread-effects"):
        k = member["id"]
        n = int(member["number"])
        for side in ("earlier", "archive", "summary", "source"):
            inspect = (n, side) in partial
            if not inspect and not (
                (n in GAINS and side != "earlier")
                or (n in {65, 72} and side in {"summary", "source"})
            ):
                continue
            r = members[k, side]
            panel = "strong" if side == "earlier" else "triage"
            arm = r["arm"]
            visible = get(folder / panel / f"{k}.0.{arm}.json")["visible"]
            assert tag(visible) == r["response"]
            allowed = pack[k]["allowed"]
            original = parse(visible, allowed)
            assert identifier(original) == r["patch"]
            copies = [("inspect", visible)] if inspect else variations(n, side, visible)
            for name, body in copies:
                edits = parse(body, allowed)
                sig = identifier(edits)
                assert (sig == r["patch"]) == inspect
                if n == 65:
                    opposite = "source" if side == "summary" else "summary"
                    assert sig == members[k, opposite]["patch"]
                row = dict(
                    number=n,
                    id=k,
                    side=side,
                    selector=member["selector"],
                    patch=r["patch"],
                    original=int(r["resolved"]),
                    response=r["response"],
                    variation=name,
                    variant=sig,
                    text_hash=tag(body),
                    prior=int((k, sig) in old),
                )
                yield row, edits


def differences(original, after):
    left, right = (r.get("outcomes", {}) for r in (original, after))
    return [
        [name, left.get(name), right.get(name)]
        for name in sorted(left.keys() | right.keys())
        if left.get(name) != right.get(name)
    ]


def evaluate(parent, queue):
    folder = parent / "real"
    outputs = parent / "countered" / "triage"
    outputs.mkdir(exist_ok=True, parents=True)
    check_env(parent)
    items = population()
    last = None
    for index, (row, edits) in enumerate(queue, 1):
        k, n, sig = row["id"], row["number"], row["variant"]
        item = items[k]
        if k != last:
            args = runtime(item, parent)
            before, _ = controls(folder, item)
            assert before
            last = k
        original = get(post_path(folder, k, row["patch"]))
        inspect = row["variation"] == "inspect"
        results = []
        for i in range(1, 2 if inspect else 3):
            path = outputs / f"{k}.{sig}.{i}.json"
            if not path.exists():
                write(path, test(args, item, edits, explain=inspect))
            raw = get(path)
            locations = raw.pop("locations", {})
            decision = outcome(item["spec"], before, raw)
            failed = sorted(name for name, v in raw.get("outcomes", {}).items() if v == "failed")
            results.append(
                dict(
                    status=decision["status"],
                    resolved=int(decision["resolved"]),
                    error=decision.get("error", ""),
                    total=len(raw.get("outcomes", {})),
                    flipped=decision.get("flipped"),
                    lost=decision.get("lost"),
                    missing=decision.get("missing"),
                    test_hash=identifier(raw),
                    check=raw.get("outcomes", {}).get(row["selector"]),
                    changed=differences(original, raw),
                    matches=int(original == raw),
                    failed=failed,
                    sites={k: v[:2] for k, v in locations.items()},
                )
            )
        focus = {}
        if n != 65:
            files = {
                name: apply(
                    git(item["mirror"], "show", item["meta"]["base"] + ":" + name).decode(), vals
                )
                for name, vals in edits.items()
            }
            focus = checks(parent, k, n, args, files)
        print(
            index,
            n,
            row["side"],
            row["variation"],
            [v["status"] for v in results],
            [focus.get(f"trial{i}") for i in (1, 2)],
            flush=True,
        )
        yield dict(index=index, **row, tests=results, focus=focus)


def run(parent, plan):
    queue = list(schedule(parent))
    cells = [r for r, _ in queue]
    assert len(cells) == 29 and len({(r["id"], r["side"], r["variation"]) for r in cells}) == 29
    target = DEST / "triage-trials.jsonl"
    assert plan or target.exists()
    lines(target, cells)
    print("Prepared", len(cells), "including", sum(r["prior"] for r in cells), "prior variants")
    if not plan:
        lines(DEST / "triage-tests.jsonl", list(evaluate(parent, queue)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["plan", "test"])
    p.add_argument("--root", type=Path, required=True)
    a = p.parse_args()
    run(a.root.resolve(), a.phase == "plan")
