"""Collect voluntary saves and searchable review comparisons with native clients."""

import json
import os
import subprocess
from pathlib import Path

from field_lab.history import digest, pack
from field_lab.implement import changes
from field_lab.run import save
from forward_lab.archive import load
from forward_lab.continuation import reduce_attempt
from forward_lab.freeze import log, selection
from forward_lab.read import origins, prepare, stamp
from forward_lab.runtime import launch
from forward_lab.setup import diff, store_digest, workspace
from forward_lab.write import base, common
from native_lab.bundle import VERSIONS, require
from native_lab.clients import MODELS as NAMES
from native_lab.clients import run
from native_lab.evidence import records, scrub

from .archive import (
    CASE,
    LINKED,
    MODELS,
    assignments,
    interventions,
    request,
    retrieval,
    schedule,
    worklog,
)
from .frame import ROOT

BRANCH = "work/candidate"


def read(path):
    return json.loads(path.read_text())


def inputs(a):
    tasks = assignments()
    mapping = origins(load())
    files = worklog(a.source / "click.git", mapping, tasks[CASE])
    index = retrieval(tasks[CASE], files)
    return tasks, mapping, files, index


def start_store(a, i, arm):
    return a.out / "seeds" / arm if arm in LINKED else base(a.stores, i)


def validate(row, mapping, arm, i):
    earlier = mapping[i, "usual"]["initial"]
    if arm not in LINKED:
        require(earlier == row and len(row) == 20, "Wrong background")
        return
    texts, spans = interventions(mapping)
    extra = diff(earlier, row)
    require(i == CASE and len(extra) == 1 and not diff(row, earlier), "Wrong number of links")
    require(extra[0]["reason"] == texts[arm] and extra[0]["spans"] == spans, "Wrong link")


def setup(a, tasks, mapping, files, index):
    a.cache.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)
    prepare(a, [t for i, t in tasks.items() if i != CASE])
    repo = a.source / "click.git"
    pack(repo, a.cache, tasks[CASE]["parent"])
    pack(repo, a.cache, mapping[CASE, "usual"]["snapshot"]["commit"])
    texts, spans = interventions(mapping)
    clean = base(a.stores, CASE)
    require(store_digest(clean) == mapping[CASE, "usual"]["prior"], "Changed seed")
    for arm, text in texts.items():
        target = start_store(a, CASE, arm)
        if not target.exists():
            with workspace(a, CASE, saved=clean) as w:
                w.m3m("link", *[selection(s) for s in spans], "--reason", text)
                w.save_store(target)
        with workspace(a, CASE, saved=target) as w:
            validate(w.initial, mapping, arm, CASE)
    with workspace(a, CASE, tasks[CASE]["parent"], clean) as w:
        open_task(w, a, tasks[CASE], files)
        require(changed(w, files) == {}, "Worklog changed tree")
        hits = subprocess.check_output(["rg", "-l", "chained group completion"], cwd=w.repo, text=True)
        require(index["ranking"][0]["path"] in hits.splitlines(), "Review not visible")
    print(index["files"], index["bytes"], index["ranking"][0])


def open_task(w, a, task, files):
    w.check_absent([task["commit"]])
    w.git("switch", "-q", "-c", BRANCH)
    launch(w, a.python)
    for path, content in files.items():
        f = w.repo / path
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("x") as stream:
            stream.write(content)


def changed(w, files):
    require(w.git("branch", "--show-current").strip() == BRANCH, "Unexpected branch")
    edits = changes(w)
    archive = {p: edits.pop(p) for p in list(edits) if p.startswith("worklog/")}
    require(archive == files, "Worklog altered or invisible")
    return edits


def check_saved(w, out, row):
    # Fresh CLI, independent copy of the post-run store, same working files.
    clone = w.root / "copy"
    row["saved"] = w.save_store(clone)
    env = dict(w.env, M3M_STORE=str(clone))
    state = subprocess.check_output([w.cli, "status", "--json"], cwd=w.repo, env=env)
    require(row["after"] == records(json.loads(state)), "Links did not reopen")
    require(w.save_store(out / "saved") == row["saved"], "Store changed during check")
    row["reopened"] = True


def collect(a, order, job, tasks, mapping, files, index, fp):
    i, arm, repeat = job
    t = tasks[i]
    out = a.out / a.model / f"{order:02d}"
    path = out / "result.json"
    corpus = files if i == CASE and arm != "git" else {}
    saved = start_store(a, i, arm)
    prior = store_digest(saved)
    if arm not in LINKED:
        require(mapping[i, "usual"]["prior"] == prior, "Wrong starting copy")
    props = dict(
        case=i,
        model=a.model,
        requested=NAMES[a.model],
        repeat=repeat,
        order=order,
        arm=arm,
        prompt=request(t, a.model, arm, index),
        fingerprint=fp,
        prior=prior,
        branch=BRANCH,
        corpus=index["digest"] if corpus else None,
    )
    if path.exists():
        row = read(path)
        require(all(row[k] == v for k, v in props.items()), "Prior inputs changed")
        require(not row["overage"] and not row["warnings"], "Review prior assignment")
        return
    print("start", a.model, order, i, arm, repeat, flush=True)
    out.mkdir(parents=True)
    with workspace(a, i, t["parent"], saved) as w:
        validate(w.initial, mapping, arm, i)
        open_task(w, a, t, corpus)
        before = log(w.store)
        row = dict(**props, initial=w.initial, snapshot=w.info)
        save(out / "start.json", row)
        attempt = run(w, a.model, a.plugin, row["prompt"], out / "events.jsonl")
        save(out / "client.json", attempt)
        edits = changed(w, corpus)
        row.update(after=records(w.facts()), seconds=attempt["seconds"])
        events = log(w.store)
        require(events[: len(before)] == before, "Store prefix changed")
        row["events"] = events[len(before) :]
        check_saved(w, out, row)
        save(out / "state.json", dict(**row, changes=edits))
        attempt.update(model=a.model, requested=NAMES[a.model])
        row.update(**reduce_attempt(attempt))
        save(path, dict(**scrub(row), changes=edits))
    print("done", a.model, order, "tools", len(row["tools"]), "files", len(edits), flush=True)
    require(not row["warnings"] and not row["overage"], "Inspect client")


def fingerprint(a):
    fp = stamp(a)
    for name in [
        "log_lab/archive.py",
        "log_lab/trials.py",
        "notes/logs-trials.md",
        "results/forward-later.json",
        "forward_lab/extension.py",
        "forward_lab/wording.py",
    ]:
        fp[name] = digest((ROOT / name).read_bytes())
    for part in ["context", "skill", "engine"]:
        require(fp[part] == VERSIONS[part + "_sha256"], "Unexpected plugin")
    client = VERSIONS["codex" if a.model == "sol" else "claude_code"]
    require(client in fp["client"], "Changed client")
    return fp


def main():
    p = common()
    p.add_argument("--stores", type=lambda s: Path(s).resolve(), required=True)
    p.add_argument("--python", type=lambda s: Path(s).absolute(), required=True)
    p.add_argument("--model", choices=MODELS)
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--limit", type=int)
    a = p.parse_args()
    os.umask(0o077)
    context = inputs(a)
    if a.prepare:
        return setup(a, *context)
    if not a.model:
        p.error("Specify --model or --prepare")
    fp = fingerprint(a)
    for k, job in enumerate(list(schedule(a.model))[: a.limit], 1):
        collect(a, k, job, *context, fp)


if __name__ == "__main__":
    main()
