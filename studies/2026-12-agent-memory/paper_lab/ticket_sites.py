"""Reproduce M disagreements in isolation, retaining fresh failures outside the scores."""

import argparse
import re
from pathlib import Path

from .adjudicate import identifier, test
from .collect import sha, write
from .effects import DEST, data, lines_of
from .handoff import previous
from .packets import tag
from .real import population, runtime
from .score import get, lines
from .selector_evidence import encode, private
from .survival import check_env
from .ticket_grade import submission

ARMS = ("archive", "summary", "source")


def fetch(parent, item, record):
    k = record["id"]
    folder = previous(parent / "tickets" / k / record["arm"])
    assert sha(folder / "source.json") == record["source_sha"]
    status, files = submission(folder, item)
    assert status == "patch" and identifier(files) == record["patch"]
    return files


def checked(path, task, item, **kwargs):
    if not path.exists():
        write(path, test(task, item, **kwargs))
    return get(path)


def target_only(home, item, task, changes):
    # The complete-files check in submission already excludes the original test files.
    (target,) = item["spec"]["FAIL_TO_PASS"]
    assert re.fullmatch(r"[a-z_/]+\.py::test_\w+", target)
    assert target.partition("::")[0] in task[-1]
    restricted = (*task[:-1], [target])
    runs = {}
    for label in ("opening", "integrated", *ARMS):
        attempts = []
        for trial in (1, 2):
            path = home / f"{label}-{trial}.json"
            out = checked(
                path,
                restricted,
                item,
                reference=label == "integrated",
                complete_files=changes.get(label),
            )
            attempts.append(encode([target], out))
        runs[label] = attempts
        print("isolated", label, attempts, flush=True)
    return dict(name=target, attempts=runs)


def work(parent):
    check_env(parent)
    items = population()
    labels = {r["id"]: r["number"] for r in data("thread-effects")}
    states = {r["id"]: r for r in lines_of("test-evidence")}
    index = {(row["id"], row["arm"]): row for row in data("ticket-repairs")}
    jobs = []
    for k in labels:
        if (k, "summary") not in index:
            continue
        if index[k, "summary"]["resolved"] == index[k, "archive"]["resolved"]:
            continue
        loser = next(index[k, a] for a in ARMS[:2] if index[k, a]["resolved"] == "0")
        jobs.append(loser)
    assert len(jobs) == 13
    report = []
    for loser in sorted(jobs, key=lambda v: (v["status"] == "runtime", int(labels[v["id"]]))):
        k = loser["id"]
        item = items[k]
        home = parent / "ticket-sites" / k
        home.mkdir(exist_ok=True, parents=True)
        task = runtime(item, parent)
        files = fetch(parent, item, loser)
        sealed, _ = private(parent, "ticket", k, loser)
        raw = {}
        if loser["status"] == "runtime":
            assert all(r.get("error") for r in sealed)
            changes = {arm: fetch(parent, item, index[k, arm]) for arm in ARMS}
            raw["isolated"] = target_only(home, item, task, changes)
        path = home / "trace.json"
        again = checked(path, task, item, complete_files=files, explain=True)
        sites = again.pop("locations", {})
        check_set = set(item["spec"]["FAIL_TO_PASS"]) | set(item["spec"]["PASS_TO_PASS"])
        names = check_set | set(again.get("outcomes", {}))
        for trial in sealed:
            names.update(trial.get("outcomes", {}))
        names = {tag(k + "\0" + n): n for n in names}
        ordered = [names.get(h, h) for h in states[k]["names"]]
        assert names.keys() <= set(states[k]["names"])
        failed = {
            q: sites.get(q, [])[:2] for q, v in again.get("outcomes", {}).items() if v == "failed"
        }
        assert sites.keys() <= failed.keys()
        raw.update(
            id=k,
            number=int(labels[k]),
            loser=loser["arm"],
            patch=loser["patch"],
            matches=[again == v for v in sealed],
            diagnostic=encode(ordered, again),
            failed=failed,
        )
        report.append(raw)
        print(raw["number"], raw["matches"], len(failed), flush=True)
    lines(DEST / "ticket-sites.jsonl", sorted(report, key=lambda v: v["number"]))


if __name__ == "__main__":
    cmd = argparse.ArgumentParser()
    cmd.add_argument("--root", type=Path, required=True)
    options = cmd.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    work(options.root.resolve())
