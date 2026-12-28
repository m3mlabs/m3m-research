"""Restricted execution of each M submission twice, blind to its arm and its delivery history."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.controls import paths

from .adjudicate import identifier, test
from .after_execute import execute
from .after_plan import source
from .collect import sha, write
from .effects import data
from .handoff import previous
from .packets import tag
from .patch_records import controls
from .real import population, runtime
from .recheck import outcome
from .score import get, integrity
from .survival import check_env
from .ticket_run import ordered, separate


def checks():
    cases = {}
    for ref in data("choices-reference"):
        if ref["tree"] == "accepted" and ref["probe"]:
            n = int(ref["number"])
            assert tag(source(n)) == ref["probe"]
            assert ref["trial1"] == ref["trial2"] == "pass"
            cases[ref["id"]] = (n, ref["selector"], ref["probe"])
    assert len(cases) == 24
    return cases


def submission(place, item):
    assert "source.json" in integrity(place)["hashes"]
    body = get(place / "source.json")
    changes = body["changes"]
    reserved = set(item["meta"]["test_paths"]) | set(paths(item["spec"]))
    if body["invalid"] or reserved.intersection(changes):
        return "invalid", {}
    return ("patch" if changes else "empty"), changes


def result(root, k, patch, trial, panel="ticket"):
    assert panel in ("ticket", "unmarked")
    return root / (panel + "-tests") / k / f"{patch}.{trial}.json"


def execute_once(args, item, files, choice):
    raw = test(args, item, complete_files=files)
    if not choice:
        return dict(raw=raw)
    n, selector, probe = choice
    assert selector in item["spec"]["FAIL_TO_PASS"]
    status = execute(args, item, files, n)["status"]
    return dict(
        raw=raw,
        number=n,
        probe=probe,
        focused=status,
        selector=raw.get("outcomes", {}).get(selector, "unobserved"),
    )


def evaluate(root, k, item, entry, choice, panel="ticket"):
    if not entry:
        return 0
    before, _ = controls(root / "real", item)
    assert before
    args = runtime(item, root)
    for sig, trial, files in entry:
        assert files and sig == identifier(files)
        dest = result(root, k, sig, trial, panel)
        dest.parent.mkdir(exist_ok=True, parents=True)
        report = execute_once(args, item, files, choice)
        decision = outcome(item["spec"], before, report["raw"])
        write(dest, dict(id=k, trial=trial, patch=sig, **report, decision=decision))
    return len(entry)


def checks_for(place, root, item, choice, panel="ticket"):
    k = item["meta"]["id"]
    status, files = submission(place, item)
    row = dict(submission=status, file_count=len(files))
    if not files:
        return dict(**row, status=status, resolved=0, double=0, disagree=0, unclear=0)
    sig = identifier(files)
    row["patch"] = sig
    before, _ = controls(root / "real", item)
    assert before
    done = []
    for i in (1, 2):
        path = result(root, k, sig, i, panel)
        raw = get(path)
        assert (k, sig, i) == (raw["id"], raw["patch"], raw["trial"])
        assert outcome(item["spec"], before, raw["raw"]) == raw["decision"]
        if choice:
            n, selector, probe = choice
            assert raw["probe"] == probe and n == raw["number"]
            assert raw["selector"] == raw["raw"].get("outcomes", {}).get(selector, "unobserved")
            row["focused" + str(i)] = raw["focused"]
            row["target" + str(i)] = raw["selector"]
            row["program"] = probe
        row["test" + str(i)] = sha(path)
        done.append(raw["decision"])
    first, second = done
    for name in [
        "failed_before",
        "required",
        "flipped",
        "lost",
        "stayed",
        "regressions",
        "missing",
    ]:
        row[name] = first.get(name)
    ambiguous = any(
        d["status"] in {"control", "missing_selector", "runtime", "invalid_labels"}
        and d.get("error") not in {"SyntaxError", "IndentationError"}
        for d in done
    )
    disagree = int(first["resolved"] != second["resolved"])
    return dict(
        **row,
        status=first["status"],
        error=first.get("error", ""),
        repeat=second["status"],
        second_error=second.get("error", ""),
        resolved=int(first["resolved"]),
        second=int(second["resolved"]),
        double=int(first["resolved"] and second["resolved"]),
        disagree=disagree,
        unclear=int(ambiguous or disagree),
    )


def queue(root, items, jobs):
    for job in jobs:
        k = job["id"]
        item = items[k]
        assert item["meta"]["base"] == job["base"]
        todo = {}
        for arm in separate(job):
            receipt = previous(root / "tickets" / k / arm)
            if not receipt:
                continue
            _, files = submission(receipt, item)
            if files:
                todo[identifier(files)] = files
        entries = [
            (sig, i, files)
            for sig, files in sorted(todo.items())
            for i in (1, 2)
            if not result(root, k, sig, i).exists()
        ]
        if entries:
            yield k, entries


def rehearse(parent):
    """Check the operator pipeline on two finished F cases without opening a new M trial."""
    check_env(parent)
    cases, items = checks(), population()
    for label in ("1", "0"):
        old = next(
            r
            for r in data("field-repairs")
            if r["resolved"] == label
            and not r["reuse"]
            and r["patch"]
            and (label == "0" or r["id"] in cases)
        )
        k = old["id"]
        item = items[k]
        place = previous(parent / "field" / k / old["arm"])
        status, files = submission(place, item)
        assert status == "patch" and identifier(files) == old["patch"]
        before, _ = controls(parent / "real", item)
        args = runtime(item, parent)
        for _ in (1, 2):
            run = execute_once(args, item, files, cases.get(k))
            assert outcome(item["spec"], before, run["raw"])["status"] == old["status"]
            if label == "1":
                assert run["selector"] == "passed"
        print("Matched", k, old["status"], run.get("focused"), flush=True)


def run(parent, workers):
    if not __debug__ or workers <= 0:
        raise ValueError("Use checked execution")
    jobs = ordered()
    check_env(parent)
    items = population()
    probes = checks()
    todo = list(queue(parent, items, jobs))
    print("Jobs", len(todo), "executions", sum(len(trials) for _, trials in todo), flush=True)

    def one(rec):
        k, entries = rec
        return evaluate(parent, k, items[k], entries, probes.get(k))

    with ThreadPoolExecutor(workers) as pool:
        complete = 0
        for i, n in enumerate(pool.map(one, todo), 1):
            complete += n
            if i % 10 == 0 or i == len(todo):
                print("Completed", i, len(todo), complete, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--rehearse", action="store_true")
    a = p.parse_args()
    if a.rehearse:
        rehearse(a.root.resolve())
    else:
        run(a.root.resolve(), a.workers)
