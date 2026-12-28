"""Replay distinct saved stores into fresh sessions on untouched historical parents."""

import json
import os
from pathlib import Path
from random import Random

from field_lab.history import digest, git, pack, show
from field_lab.implement import HINT, changes
from field_lab.run import save
from native_lab.bundle import require
from native_lab.clients import MODELS, run
from native_lab.evidence import records, scrub

from .archive import OUT, load
from .continuation import reduce_attempt
from .setup import ROOT, sample, store_digest, workspace
from .write import base, common, folder, version

ARMS = ("omit", "usual", "asked", "checked")
CODE = (
    " Include a focused regression test. Check your change using the local checkout, Python 3.12 "
    "and python -m pytest. Use targeted tests. Stay inside this project. Do not install anything, "
    "contact external services or commit. Summarize the change and any limitations."
)
STATIC = (
    " Use the local checkout and Git as needed. Give a concise recommendation with supporting "
    "file locations and a practical verification step. Leave project files unchanged. Do not "
    "run project code, install packages or contact external services."
)


def prompt(task, model):
    end = CODE + (HINT if model == "sonnet" else "") if task["kind"] == "code" else STATIC
    return task["request"] + end


def origins(rows):
    return {(r["case"], r["arm"]): r for r in rows}


def source_row(mapping, i, arm):
    return mapping[i, "usual" if arm == "omit" else arm]


def representative(mapping, i, arm):
    if arm == "omit":
        return arm
    r = mapping[i, arm]
    if not r["events"]:
        require(r["initial"] == r["after"], "Missing events")
        return "omit"
    return arm


def blocks(tasks, rows, model, repeat=0):
    """Run each nonempty store separately, spreading variants across blocks."""
    rng = Random(174792 + 73 * repeat + (model == "sonnet"))
    mapping = origins(rows)
    arms = {}
    for t in tasks:
        i = t["case"]
        require(i not in arms, "Two assignments for the same earlier change")
        group = [arm for arm in ARMS if representative(mapping, i, arm) == arm]
        rng.shuffle(group)
        arms[i] = group
    result = []
    for k in range(len(ARMS)):
        group = [(i, seq[k]) for i, seq in arms.items() if k < len(seq)]
        rng.shuffle(group)
        result.extend(group)
    return result


def index(tasks):
    entries = sample()
    seen = {}
    commits = set()
    for t in tasks:
        i = t["case"]
        require(i in entries and i not in seen, "Invalid earlier event")
        require(t["commit"] not in commits, "Duplicate later task")
        require(t["kind"] in ("code", "static") and t["request"].strip(), "Missing task")
        require(t["commit"] not in t["request"], "Reference exposed")
        seen[i] = t
        commits.add(t["commit"])
    return seen


def check_parent(repo, t):
    earlier = sample()[t["case"]]["commit"]
    commit = t["commit"]
    parent = show(repo, "rev-parse", commit + "^1")
    git(repo, "merge-base", "--is-ancestor", earlier, parent)
    days = [int(show(repo, "show", "-s", "--format=%ct", s)) for s in (earlier, commit)]
    require(0 <= days[1] - days[0] <= 180 * 86400, "Later task outside the observation window")
    return parent


def prepare(a, tasks):
    for i, t in index(tasks).items():
        repo = a.source / (sample()[i]["project"] + ".git")
        pack(repo, a.cache, check_parent(repo, t))


def open_trial(a, mapping, t, arm):
    i = t["case"]
    row = source_row(mapping, i, arm)
    status = base(a.out, i) if arm == "omit" else folder(a.out, i, arm) / "saved"
    require(store_digest(status) == row["prior" if arm == "omit" else "saved"], "Changed handoff")
    repo = a.source / (sample()[i]["project"] + ".git")
    return workspace(a, i, head=check_parent(repo, t), saved=status)


def check_start(w, mapping, t, arm):
    row = source_row(mapping, t["case"], arm)
    require(w.initial == row["initial" if arm == "omit" else "after"], "Wrong memory at source")
    w.check_absent([t["commit"]])


def target(out, model, repeat, i, arm):
    return out / "readers" / f"{model}-{repeat}" / f"{i:02d}" / arm


def collect(a, t, arm, k, mapping, fingerprint):
    from .runtime import launch

    i = t["case"]
    out = target(a.out, a.model, a.repeat, i, arm)
    result = out / "result.json"
    props = dict(
        case=i,
        model=a.model,
        requested=MODELS[a.model],
        repeat=a.repeat,
        order=k,
        arm=arm,
        prompt=prompt(t, a.model),
        fingerprint=fingerprint,
    )
    if result.exists():
        old = json.loads(result.read_text())
        require(all(old[key] == v for key, v in props.items()), "Reader changed")
        require(not old["warnings"] and not old["overage"], "Inspect earlier reader")
        return
    require(representative(mapping, i, arm) == arm, "Empty stores must share the omission comparison")
    print("start", a.model, k, i, arm, flush=True)
    with open_trial(a, mapping, t, arm) as w:
        check_start(w, mapping, t, arm)
        if t["kind"] == "code":
            launch(w, a.python)
        row = dict(**props, initial=w.initial, snapshot=w.info)
        out.mkdir(parents=True)
        save(out / "start.json", row)
        # This is the first encounter with the store at the later revision.
        attempt = run(w, a.model, a.plugin, row["prompt"], out / "events.jsonl")
        save(out / "client.json", attempt)
        edits = changes(w)
        row.update(after=records(w.facts()), seconds=attempt["seconds"])
        save(out / "state.json", dict(**row, changes=edits))
        attempt.update(model=a.model, requested=MODELS[a.model])
        row.update(**reduce_attempt(attempt))
        save(result, dict(**scrub(row), changes=edits))
    print("done", a.model, k, i, "tools", len(row["tools"]), "files", len(edits), flush=True)
    require(not row["warnings"] and not row["overage"], "Review client events")
    require(t["kind"] == "code" or not edits, "Check unexpected edits")


def tasks(out=OUT):
    return json.loads((out / "forward-tasks.json").read_text())


def stamp(a):
    fingerprint = version(a, a.model)
    for name in [
        "forward_lab/read.py",
        "forward_lab/runtime.py",
        "forward_lab/continuation.py",
        "field_lab/implement.py",
        "results/forward-seal.json",
        "results/forward-tasks.json",
    ]:
        fingerprint[name] = digest((ROOT / name).read_bytes())
    return fingerprint


def main():
    p = common()
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--limit", type=int)
    p.add_argument("--repeat", type=int, default=0)
    p.add_argument("--only", type=int, nargs="+")
    p.add_argument("--python", type=lambda v: Path(os.path.abspath(v)))
    p.add_argument("--model", choices=["sol", "sonnet"])
    a = p.parse_args()
    cases = tasks()
    if a.prepare:
        return prepare(a, cases)
    if not a.model or not a.python:
        p.error("Select --prepare or specify --model and --python.")
    rows = load()
    mapping = origins(rows)
    assigned = index(cases)
    fingerprint = stamp(a)
    for k, (i, arm) in enumerate(blocks(cases, rows, a.model, a.repeat)[: a.limit], 1):
        if a.only and i not in a.only:
            continue
        collect(a, assigned[i], arm, k, mapping, fingerprint)


if __name__ == "__main__":
    main()
