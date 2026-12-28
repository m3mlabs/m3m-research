"""Independent test of older behaviors on the F inputs and submissions."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git

from .collect import write
from .design import ROOT
from .handoff import previous
from .ranking import index
from .real import population
from .score import get, integrity, lines, table
from .survival import check_env, eligible, labels, run


def freeze_one(folder, selected, items, item, output):
    if not selected:
        return dict(selected=[], qualified=[], attempts=[])
    current = item["meta"]
    rev = current["base"]
    if not output.is_file():
        original = run(folder, item, rev, selected)
        repeat = run(folder, item, rev, selected)
        official = run(folder, item, rev, selected, patch=item["spec"]["patch"])
        eligible_names = (
            labels(original, "passed") & labels(repeat, "passed") & labels(official, "passed")
        )
        write(
            output,
            dict(
                selected=selected,
                qualified=sorted(eligible_names),
                attempts=[original, repeat, official],
            ),
        )
    decision = get(output)
    assert selected == decision["selected"]
    return decision


def protections(out, folder, items, job):
    k = job["id"]
    now = items[k]
    assert job["head"] == now["meta"]["base"]
    prior = {}
    for source in job["prior"]:
        before = items[source]
        assert eligible(before["meta"], now["meta"])
        git(now["mirror"], "merge-base", "--is-ancestor", before["meta"]["landing"], job["head"])
        prior[source] = before["spec"]["FAIL_TO_PASS"]
    selected = sorted({name for tests in prior.values() for name in tests})
    result = freeze_one(folder, selected, items, now, out / f"{k}.json")
    qualified = set(result["qualified"])
    explicit = set(now["spec"]["PASS_TO_PASS"])
    main_files = set(now["meta"]["test_paths"])
    return dict(
        id=k,
        project=now["meta"]["repo"],
        prior=prior,
        required_overlap=sorted(explicit & qualified),
        file_overlap=sorted(v for v in qualified if v.split("::", 1)[0] in main_files),
        represented=sorted(
            prev for prev, checks in prior.items() if qualified.intersection(checks)
        ),
        **result,
    )


def older(out, envs, items, job, history, submissions, arm):
    key = job["id"]
    selected = history["qualified"]
    path = previous(submissions / key / arm)
    if not path:
        raise ValueError("Missing F attempt")
    integrity(path)
    item = items[key]
    files = get(path / "source.json")
    assert not files["invalid"]
    before = get(path / "verdict.json")
    target = out / f"{key}.{arm}.json"
    if not target.exists():
        trials = []
        if selected and files["changes"]:
            for i in range(2):
                attempt = run(envs, item, job["head"], selected, changes=files["changes"])
                trials.append(attempt)
                if not labels(attempt, "failed"):
                    break
        write(target, dict(trials=trials, selected=selected))
    record = get(target)
    assert selected == record["selected"]
    trials = record["trials"]
    verified = (
        labels(trials[0], "failed") & labels(trials[1], "failed") if len(trials) == 2 else set()
    )
    missing = set()
    if selected and trials:
        missing = set(selected) - labels(trials[0], "passed") - verified
    return (
        dict(
            id=key,
            project=job["project"],
            arm=arm,
            protected=len(selected),
            overlapping=len(history["required_overlap"]),
            historical_failures=len(verified),
            outside_suite=len(verified - set(history["file_overlap"])),
            other=len(missing),
            actual=int(bool(trials)),
            changed=int(bool(files["changes"])),
            primary=int(before["resolved"]),
            retained=int(before["resolved"] and not verified),
            conservative=int(before["resolved"] and not verified and not missing),
        ),
        dict(id=key, arm=arm, verified=sorted(verified), unknown=sorted(missing), **record),
    )


def main(out, folder, workers, submissions):
    out.mkdir(exist_ok=True, parents=True)
    check_env(folder)
    items = population()
    jobs = index(ROOT / "paper/field.jsonl")
    assert sum(len(job["prior"]) for job in jobs.values()) == 614
    with ThreadPoolExecutor(workers) as pool:
        histories = list(pool.map(lambda j: protections(out, folder, items, j), jobs.values()))
    by_key = {h["id"]: h for h in histories}
    lines(ROOT / "paper/protected.jsonl", histories)
    print(
        len(histories),
        "jobs",
        sum(bool(h["qualified"]) for h in histories),
        "protected",
        sum(len(h["represented"]) for h in histories),
        "surviving earlier pairings",
        flush=True,
    )
    if not submissions:
        return
    tasks = [
        (out, folder, items, job, by_key[key], submissions, arm)
        for key, job in jobs.items()
        for arm in (job["arms"] if job["count"] else ["reset"])
    ]
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda t: older(*t), tasks))
    table(ROOT / "paper/retained.csv", [row for row, _ in results])
    lines(ROOT / "paper/retained.jsonl", [record for _, record in results])
    print("Graded", len(results), "submissions")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--field", type=Path)
    a = p.parse_args()
    main(a.out.resolve(), a.envs.resolve(), a.workers, a.field.resolve() if a.field else None)
