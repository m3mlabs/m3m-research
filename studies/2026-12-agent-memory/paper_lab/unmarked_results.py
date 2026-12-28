"""Restricted rechecks and route accounting on the schedule with no discussion hint."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.session import fingerprint

from .adjudicate import identifier
from .effects import DEST, data, lines_of
from .observe import normalized
from .real import population
from .score import lines, table
from .selector_evidence import per_job
from .survival import check_env
from .ticket_evidence import check_one, materials
from .ticket_grade import checks, checks_for, evaluate, result, submission
from .ticket_prepare import REQUEST, THREAD
from .unmarked import PAIR, inventory, roster

PANEL = "unmarked"


def context():
    sources = {r["id"]: r for r in lines_of("triage")}
    obligations = {r["id"]: r for r in data("thread-judgments")}
    return sources, obligations


def duplicate_text(parent):
    sources, labels = context()
    for job, _ in roster():
        k = job["id"]
        text = materials(parent, job, sources[k], labels[k])
        folder = parent / "tickets-ready" / k / "repo/worklog"
        files = {
            "worklog/" + f.name: f.read_bytes().decode()
            for f in folder.iterdir()
            if "worklog/" + f.name not in (REQUEST, THREAD)
        }
        assert len(files) == job["worklog"] and fingerprint(files) == job["earlier"]
        documents = [normalized(text["request"])] + [normalized(v) for v in files.values()]

        def locations(key):
            assert key
            return [bool(key in documents[0]), sum(key in d for d in documents[1:])]

        matches = []
        for index, (url, body) in enumerate(text["comments"].items(), 1):
            matches.append(
                dict(
                    index=index,
                    chars=len(body),
                    url=locations(url),
                    body=locations(body),
                    prefix=locations(body[:64]) if len(body) >= 64 else None,
                )
            )
        yield dict(
            id=k,
            archive=job["earlier"],
            documents=len(files),
            matches=matches,
            target=text["target"],
            proposal=text["proposal"],
        )


def grade(parent, workers):
    assert workers > 0
    check_env(parent)
    items = population()
    probes = checks()
    todo = defaultdict(dict)
    for job, _, _, path in inventory(parent):
        k = job["id"]
        item = items[k]
        assert item["meta"]["base"] == job["base"]
        _, files = submission(path, item)
        if files:
            todo[k][identifier(files)] = files
    work = []
    for k in sorted(todo):
        entries = [
            (sig, i, files)
            for sig, files in sorted(todo[k].items())
            for i in (1, 2)
            if not result(parent, k, sig, i, PANEL).exists()
        ]
        if entries:
            work.append((k, entries))

    def check(pair):
        k, entries = pair
        return evaluate(parent, k, items[k], entries, probes.get(k), PANEL)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        amount = 0
        for n, count in enumerate(pool.map(check, work), 1):
            amount += count
            if n % 10 == 0 or n == len(work):
                print("Complete", n, "of", len(work), "issues", amount, "executions", flush=True)
    print("Checked all requested outputs", len(work), flush=True)


def observed(parent):
    sources, labels = context()
    tickets = {}
    for job, q, arm, path in inventory(parent):
        k = job["id"]
        if k not in tickets:
            tickets[k] = materials(parent, job, sources[k], labels[k])
        head = q[PAIR.get(arm, arm)]["head"]
        effective = dict(job, prompt=q["prompt"])
        ret = check_one(effective, {arm: head}, tickets[k], arm, path, has_link=arm in PAIR)
        yield ret, path


def extract(parent):
    results = []
    decisions = []
    items = population()
    tests = checks()
    controls = defaultdict(list)
    for r in data("public-controls"):
        controls[r["id"]].append(r)
    pairs = defaultdict(list)
    for raw, path in observed(parent):
        k, a = raw["id"], raw["arm"]
        result = checks_for(path, parent, items[k], tests.get(k), PANEL)
        grade = dict(id=k, arm=a, session=raw["session"], source_sha=raw["submission"], **result)
        grade.setdefault("patch", "")
        pairs[k].append((PANEL, grade))
        results.append(raw)
        decisions.append(grade)
    lines(DEST / "unmarked-returns.jsonl", results)
    table(DEST / "unmarked-repairs.csv", decisions)
    lines(
        DEST / "unmarked-evidence.jsonl",
        (per_job(parent, items[k], controls[k], pairs[k]) for k in sorted(items)),
    )
    print("Releases", len(results), len(decisions))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["overlap", "grade", "extract", "audit"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    root = args.root.resolve()
    if not __debug__:
        raise SystemExit("Checks required")
    if args.phase == "overlap":
        lines(DEST / "unmarked-overlap.jsonl", duplicate_text(root))
    if args.phase == "audit":
        print("Trace count", sum(1 for _ in observed(root)))
    if args.phase == "grade":
        grade(root, args.workers)
    if args.phase == "extract":
        extract(root)
