"""Measure the feedback available before adding the later task's regression tests."""

import argparse
import io
import tarfile
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from field_lab.history import git
from replay_lab.controls import paths

from .adjudicate import identifier
from .after_execute import later_tests
from .collect import write
from .effects import DEST, data, lines_of
from .field_probes import obtain
from .handoff import previous
from .local import packets
from .packets import tag
from .real import population, runtime
from .repair import apply
from .represent import historical_files
from .score import get, lines
from .selector_evidence import encode
from .survival import check_env, files_at, overlay
from .ticket_grade import submission
from .triage_trials import schedule


def panel(parent, name):
    """Build the complete map including missing submissions and file identities."""
    items = population()
    work = defaultdict(dict)
    members = defaultdict(list)
    jobs = {r["id"] for r in data("thread-effects")}
    assert len(jobs) == 114

    def register(k, role, arm, label, patch, files):
        variant = identifier(files) if files or role == "opening" else ""
        if variant:
            assert work[k].setdefault(variant, files) == files
        members[k].append(dict(role=role, arm=arm, label=label, patch=patch, variant=variant))

    indexed = {r["id"]: r for r in lines_of("after-frame")}
    for k in sorted(jobs):
        item = items[k]
        prior = indexed[k]
        assert prior["base"] == item["meta"]["base"]
        assert prior["environment"] == list(item["environment"])
        assert prior["test"] == tag(item["spec"]["test_patch"])
        _, _, files = historical_files(item)
        assert sorted(files) == prior["files"]
        register(k, "opening", "", "", "", {})
        register(k, "reference", "", "", prior["forward"], files)

    pack = packets(parent / "real")[0] if name == "triage" else None
    for r in data(name + "-repairs"):
        k = r["id"]
        assert k in jobs
        if name == "triage":
            files = obtain(r, name, parent, pack[k], items[k])
        else:
            status, files = submission(previous(parent / "tickets" / k / r["arm"]), items[k])
            assert status == r["submission"]
            if files:
                assert identifier(files) == r["patch"]
        assert bool(files) == bool(r["patch"])
        register(k, name, r["arm"], "", r["patch"], files)
    if name == "triage":
        changes = list(schedule(parent))
        assert [r for r, e in changes] == lines_of("triage-trials")
        for r, edits in changes:
            if r["variation"] == "inspect":
                continue
            k = r["id"]
            item = items[k]
            base = item["meta"]["base"]
            files = {
                path: apply(git(item["mirror"], "show", base + ":" + path).decode(), values)
                for path, values in edits.items()
            }
            register(k, "diagnostic", r["side"], r["variation"], r["variant"], files)
    return items, work, members


def case(item):
    t = item["meta"]
    selected = paths(item["spec"])
    assert selected
    raw = git(item["mirror"], "ls-tree", "-z", "--name-only", t["base"], "--", *selected)
    available = sorted(s.decode() for s in raw.split(b"\0") if s)
    assert set(available) <= set(selected)
    return dict(
        id=t["id"],
        base=t["base"],
        environment=list(item["environment"]),
        selected=selected,
        available=available,
    )


def observe(args, item, files, details):
    env, archive, module, selected = args
    assert selected == details["selected"]
    with tempfile.TemporaryDirectory(prefix="opening-suite-") as path:
        root = Path(path).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as z:
            z.extractall(root, filter="data")
        available = files_at(root, [s + "::" for s in selected])
        assert available == details["available"]
        sealed = set(selected) | set(item["meta"]["test_paths"])
        assert not set(files) & sealed
        overlay(root, files, sealed)
        if not available:
            return dict(error="no_file")
        return later_tests(env, root, module, available)


def key_names(k, runs):
    raw = {q for copies in runs.values() for trial in copies for q in trial.get("outcomes", {})}
    keys = sorted((tag(k + "\0" + name), name) for name in raw)
    assert len({h for h, name in keys}) == len(keys)
    return [h for h, name in keys], [name for h, name in keys]


def record(parent, item, details, edits, requests, mode):
    k = details["id"]
    home = parent / "opening" / k
    results = {}
    args = None
    for sig, files in sorted(edits.items()):
        assert sig == identifier(files)
        seen = []
        for j in range(1, 3):
            path = home / f"{sig}.{j}.json"
            row = dict(**details, variant=sig, trial=j)
            if not path.exists():
                assert mode == "run"
                if args is None:
                    args = runtime(item, parent)
                home.mkdir(exist_ok=True, parents=True)
                observed = observe(args, item, files, details)
                write(path, dict(**row, outcome=observed))
            data = get(path)
            outcome = data.pop("outcome")
            assert data == row
            seen.append(outcome)
        results[sig] = seen
    labels, names = key_names(k, results)
    tested = [
        dict(variant=sig, runs=[encode(names, trial) for trial in group])
        for sig, group in results.items()
    ]
    return dict(**details, members=requests, selectors=labels, tested=tested)


def run(parent, name, mode, workers):
    items, edits, members = panel(parent, name)
    schedule = [case(items[k]) for k in sorted(members)]
    print(len(schedule), "issues", sum(map(len, edits.values())), "distinct inputs")
    print(sum(len(r["selected"]) != len(r["available"]) for r in schedule), "incomplete subsets")
    if mode == "plan":
        return
    if mode == "run":
        check_env(parent)
    done = {}
    with ThreadPoolExecutor(workers) as pool:
        todo = []
        for d in schedule:
            k = d["id"]
            todo.append(pool.submit(record, parent, items[k], d, edits[k], members[k], mode))
        try:
            for i, future in enumerate(as_completed(todo), 1):
                item = future.result()
                done[item["id"]] = item
                if not i % 5 or i == len(todo):
                    print(i, "of", len(todo), "issues", flush=True)
        except BaseException:
            for future in todo:
                future.cancel()
            raise
    assert done.keys() == members.keys()
    ordered = [done[k] for k in sorted(done)]
    target = "opening-" + name
    if mode == "run":
        lines(DEST / (target + ".jsonl"), ordered)
    else:
        assert lines_of(target) == ordered


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", choices=["triage", "ticket"])
    p.add_argument("phase", choices=["plan", "run", "check"])
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    run(a.root.resolve(), a.panel, a.phase, a.workers)
