"""Collect native public-review handoffs with separate stores and complete ancestor graphs."""

import os
import shlex
import subprocess
from contextlib import contextmanager
from pathlib import Path
from random import Random
from unittest.mock import patch

from field_lab.history import digest, pack
from field_lab.run import save
from forward_lab import setup
from forward_lab.continuation import reduce_attempt
from forward_lab.freeze import log
from forward_lab.runtime import launch
from forward_lab.write import common
from native_lab.bundle import require
from native_lab.clients import MODELS as NAMES
from native_lab.clients import run
from native_lab.evidence import records, scrub

from .archive import MODELS
from .field import REFRESH, TASKS, corpus, prompt
from .frame import ROOT, emit
from .trials import BRANCH, check_saved, fingerprint, read


@contextmanager
def lab(a, row, saved=None, head=None):
    # Keep the earlier sealed runner byte-for-byte intact. Only the origin registry differs.
    i = row["case"]
    origin = {k: v for k, v in row.items() if k != "title"}
    with patch.object(setup, "sample", return_value={i: origin}), setup.workspace(a, i, head, saved) as w:
        w.check_absent([TASKS[i]["commit"]] + ([REFRESH] if i == 21 else []))
        yield w


def program(w, a, files):
    w.git("switch", "-q", "-c", BRANCH)
    launch(w, a.python)
    f = w.bin / "codespell"
    f.write_text("#!/bin/sh\nexec " + shlex.quote(str(w.bin / "python")) + ' -m codespell_lib "$@"\n')
    f.chmod(0o700)
    for name, body in files.items():
        path = w.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x") as stream:
            stream.write(body)


def changes(w, files):
    require(w.git("rev-parse", "HEAD").strip() == w.head, "Client committed")
    require(w.git("branch", "--show-current").strip() == (BRANCH if files else "main"), "Branch changed")
    edits = {}
    seen = set()
    for args in [
        ("diff", "--no-renames", "--name-only", "-z", "HEAD"),
        ("ls-files", "--others", "--exclude-standard", "-z"),
    ]:
        for name in w.git(*args).split("\0"):
            if not name:
                continue
            path = w.repo / name
            require(not path.is_symlink() and path.resolve().is_relative_to(w.repo), "Invalid path")
            if name.startswith("worklog/"):
                require(name in files and path.read_bytes() == files[name].encode(), "Changed archive")
                seen.add(name)
                continue
            if path.exists():
                require(path.is_file() and path.stat().st_size < 2000000, "Unexpected file")
                edits[name] = path.read_bytes().decode()
            else:
                edits[name] = None
    require(seen == set(files), "Missing archive")
    return edits


def folder(a, i, arm):
    if arm in ("base", "linked_seed"):
        return a.out / arm / str(i)
    return a.out / a.model / str(i) / arm


def prepare(a, contexts):
    a.out.mkdir(parents=True, exist_ok=True)
    a.cache.mkdir(parents=True, exist_ok=True)
    for i, (row, files, index) in contexts.items():
        t = TASKS[i]
        for rev in [row["commit"], t["parent"]]:
            pack(a.source / (row["project"] + ".git"), a.cache, rev)
        base = folder(a, i, "base")
        if not base.exists():
            with lab(a, row) as w:
                require(len(w.initial) == 20, "Background")
                w.save_store(base)
        linked = folder(a, i, "linked_seed")
        if not linked.exists():
            with lab(a, row, base) as w:
                w.m3m("link", *t["spans"], "--reason", t["reason"])
                w.save_store(linked)
        with lab(a, row, linked, t["parent"]) as w:
            require(
                len(w.initial) == 21 and sum(m["reason"] == t["reason"] for m in w.initial) == 1, "Seed"
            )
            program(w, a, files)
            require(not changes(w, files), "Unexpected edits")
            hits = subprocess.check_output(
                ["rg", "-l", "-F", t["witness"], "worklog"], cwd=w.repo, text=True
            )
            require(index["original"] in hits.splitlines(), "Unsearchable")
            print(i, index["files"], index["ranking"][0], flush=True)


def schedule(model, indexes, volunteered):
    n = MODELS.index(model)
    for i in list(TASKS)[:: (-1 if n == 1 else 1)]:
        yield i, "writer"
    jobs = []
    for i, idx in indexes.items():
        arms = ["archive", "ranked", "linked"]
        if idx["ranking"][0]["path"] != idx["original"]:
            arms.append("original")
        if volunteered[i]:
            arms.append("volunteered")
        jobs.extend((i, arm) for arm in arms)
    Random(250243 + n).shuffle(jobs)
    yield from jobs


def collect(a, order, context, arm, fp):
    row, files, index = context
    i = row["case"]
    t = TASKS[i]
    writer = arm == "writer"
    source = folder(a, i, "base")
    if arm == "linked":
        source = folder(a, i, "linked_seed")
    if arm == "volunteered":
        source = folder(a, i, "writer") / "saved"
    prior = setup.store_digest(source)
    out = folder(a, i, arm)
    path = out / "result.json"
    task = prompt(i, row, files, index, arm)
    props = dict(
        case=i,
        model=a.model,
        requested=NAMES[a.model],
        order=order,
        arm=arm,
        prior=prior,
        prompt_sha=digest(task.encode()),
        fingerprint=fp,
        branch="main" if writer else BRANCH,
        corpus=None if writer else index["digest"],
    )
    if path.exists():
        prev = read(path)
        require(all(prev[k] == v for k, v in props.items()), "Prior assignment changed")
        require(not prev["warnings"] and not prev["overage"], "Inspect previous client")
        return bool(prev["events"])
    print("start", a.model, order, i, arm, flush=True)
    out.mkdir(parents=True)
    with lab(a, row, source, None if writer else t["parent"]) as w:
        if not writer:
            program(w, a, files)
        before = log(w.store)
        result = dict(**props, prompt=task, initial=w.initial, snapshot=w.info)
        save(out / "start.json", result)
        attempt = run(w, a.model, a.plugin, task, out / "events.jsonl")
        save(out / "client.json", attempt)
        edits = changes(w, {} if writer else files)
        require(not (writer and edits), "Assessment edited files")
        result.update(after=records(w.facts()), seconds=attempt["seconds"])
        events = log(w.store)
        require(events[: len(before)] == before, "Store prefix changed")
        result["events"] = events[len(before) :]
        check_saved(w, out, result)
        save(out / "state.json", dict(**result, changes=edits))
        attempt.update(model=a.model, requested=NAMES[a.model])
        result.update(**reduce_attempt(attempt))
        save(path, dict(**scrub(result), changes=edits))
    print(
        "done",
        a.model,
        order,
        "tools",
        len(result["tools"]),
        "files",
        len(edits),
        "events",
        len(result["events"]),
        flush=True,
    )
    require(not result["warnings"] and not result["overage"], "Inspect client")
    return bool(result["events"])


def main():
    p = common()
    p.add_argument("--dated", type=Path, required=True)
    p.add_argument("--python", type=lambda x: Path(x).absolute(), required=True)
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--model", choices=MODELS)
    p.add_argument("--limit", type=int)
    a = p.parse_args()
    os.umask(0o077)
    contexts = {i: corpus(a, i) for i in TASKS}
    indexes = {i: v[2] for i, v in contexts.items()}
    emit("field-index", indexes, not a.prepare)
    if a.prepare:
        return prepare(a, contexts)
    if not a.model:
        p.error("Choose --model or --prepare")
    fp = fingerprint(a)
    for name in [
        "log_lab/field.py",
        "log_lab/field_run.py",
        "results/logs-field-index.json",
        "results/logs-frame.json",
        "notes/logs-field.md",
    ]:
        fp[name] = digest((ROOT / name).read_bytes())
    volunteered = {}
    for order, (i, arm) in enumerate(schedule(a.model, indexes, volunteered), 1):
        if a.limit and order > a.limit:
            break
        events = collect(a, order, contexts[i], arm, fp)
        if arm == "writer":
            volunteered[i] = events


if __name__ == "__main__":
    main()
