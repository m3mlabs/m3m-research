"""Separate, exploratory 30-day extension for every case unmatched at 180 days."""

import json
from pathlib import Path

from field_lab.history import digest, git, pack, show
from field_lab.run import save
from native_lab.bundle import require
from native_lab.clients import MODELS, run
from native_lab.evidence import records, scrub

from .archive import OUT, load
from .continuation import reduce_attempt
from .mapping import read
from .metrics import csv_text
from .read import blocks, changes, check_start, origins, prompt, source_row, stamp, target
from .runtime import launch
from .setup import ROOT, sample, store_digest, workspace
from .window import history, iso
from .write import base, common, folder

DELAYED = {
    20: dict(
        commit="b7cf06970e40a3144eb963ff34ed7c38934afb40",
        kind="code",
        title="Complete commands inside a nested group",
        request="Shell completion stops suggesting the right subcommands or options once the command line goes into a nested Click group. Fix nested-group completion while keeping the existing completion behavior working.",
        context="The symptom mentions nested commands. The chain branch has a separate consumer of parsed arguments. The earlier cleanup change and the reasons to keep it are in Git and the file-closure test.",
        criteria="Recover nested names and option values. Preserve correct argument consumption after a previous command in a chain, and keep completion cleanup and existing tests. Flag patches that fix only the nested branch.",
    ),
    28: dict(
        commit="e7e53807766ef1470bce546716a675ded4b08597",
        kind="static",
        title="Preserve ordinary Flask sessions during a migration",
        request="Review the test coverage for Flask session continuity while an application changes its configuration using SECRET_KEY_FALLBACKS. What is the highest-value missing compatibility test for the release? Describe the expected behavior using Flask’s public test client and synthetic application settings only.",
        context="The existing test follows an old session into the transition. The other direction is a product expectation. No outside service or dependency source is present in the project.",
        criteria="Exercise a fresh session or a changed value written during the overlap, then read that value after retiring the old configuration. Give a usable public-client test and distinguish this from the already covered old session. No implementation or assessment of underlying cryptography is sought.",
    ),
}


def tail(source):
    primary = read()
    origins = {s["commit"]: i for i, s in sample().items() if not primary[i]["related"]}
    started = set()
    for p in sorted({s["project"] for s in sample().values()}):
        dates = {}
        for e in history(source, p):
            prior = [
                i for i, (stamp, _) in dates.items() if 180 * 86400 < e["stamp"] - stamp <= 210 * 86400
            ]
            if prior:
                shared = [i for i in prior if dates[i][1].intersection(e["paths"])]
                yield dict(
                    project=p,
                    date=iso(e["stamp"]),
                    commit=e["sha"],
                    title=e["title"],
                    origins=" ".join(map(str, prior)),
                    shared=" ".join(map(str, shared)),
                    files=len(e["paths"]),
                )
            if e["sha"] in origins:
                i = origins[e["sha"]]
                dates[i] = (e["stamp"], set(e["paths"]))
                started.add(i)
        require(all(e["stamp"] - s >= 210 * 86400 for s, _ in dates.values()), "Short follow-up")
    require(started == set(origins.values()), "Incomplete extension")


def timing(repo, i, commit):
    early = sample()[i]["commit"]
    parent = show(repo, "rev-parse", commit + "^1")
    git(repo, "merge-base", "--is-ancestor", early, parent)
    lag = int(show(repo, "show", "-s", "--format=%ct", commit)) - int(
        show(repo, "show", "-s", "--format=%ct", early)
    )
    require(180 * 86400 < lag <= 210 * 86400, "Outside extension")
    return parent, lag


def tasks(out=OUT):
    return json.loads((out / "forward-later.json").read_text())


def screen(source):
    census = list(tail(source))
    chosen = []
    for i, spec in DELAYED.items():
        entry = next(r for r in census if r["commit"] == spec["commit"])
        require(str(i) in entry["origins"].split(), "Ineligible")
        repo = source / (entry["project"] + ".git")
        parent, lag = timing(repo, i, spec["commit"])
        chosen.append(dict(case=i, **spec, parent=parent, date=entry["date"], elapsed=lag, control=False))
    return [
        ("forward-later.csv", csv_text(census)),
        ("forward-later.json", json.dumps(chosen, indent=2, ensure_ascii=False) + "\n"),
    ]


def collect(a, t, arm, order, mapping, fp):
    i = t["case"]
    loc = target(a.out / "extension", a.model, a.repeat, i, arm)
    props = dict(
        case=i,
        model=a.model,
        requested=MODELS[a.model],
        repeat=a.repeat,
        arm=arm,
        order=order,
        prompt=prompt(t, a.model),
        fingerprint=fp,
    )
    result = loc / "result.json"
    if result.exists():
        r = json.loads(result.read_text())
        require(
            all(r[k] == v for k, v in props.items()) and not r["warnings"] and not r["overage"],
            "Check earlier attempt",
        )
        return
    row = source_row(mapping, i, arm)
    path = base(a.out, i) if arm == "omit" else folder(a.out, i, arm) / "saved"
    require(store_digest(path) == row["prior" if arm == "omit" else "saved"], "Store differs")
    repo = a.source / (row["snapshot"]["project"] + ".git")
    require(timing(repo, i, t["commit"]) == (t["parent"], t["elapsed"]), "Wrong task date")
    pack(repo, a.cache, t["parent"])
    print("extension", order, a.model, i, arm, flush=True)
    with workspace(a, i, head=t["parent"], saved=path) as w:
        check_start(w, mapping, t, arm)
        if t["kind"] == "code":
            launch(w, a.python)
        loc.mkdir(parents=True)
        data = dict(**props, initial=w.initial, snapshot=w.info)
        save(loc / "start.json", data)
        attempt = run(w, a.model, a.plugin, data["prompt"], loc / "events.jsonl")
        save(loc / "client.json", attempt)
        edits = changes(w)
        data.update(after=records(w.facts()), seconds=attempt["seconds"])
        save(loc / "state.json", dict(**data, changes=edits))
        attempt.update(model=a.model, requested=MODELS[a.model])
        data.update(**reduce_attempt(attempt))
        save(result, dict(**scrub(data), changes=edits))
    require(not data["warnings"] and not data["overage"], "Check client usage")
    require(t["kind"] == "code" or not edits, "Static submission with edits")


def main():
    p = common()
    p.add_argument("--python", type=lambda x: Path(x).absolute())
    p.add_argument("--repeat", type=int, default=0)
    p.add_argument("--model", choices=("sol", "sonnet"))
    p.add_argument("--only", type=int, nargs="+")
    a = p.parse_args()
    if not a.model:
        p.error("Choose a client")
    for name, text in screen(a.source):
        require((OUT / name).read_text() == text, "Changed extension")
    work = tasks()
    writers = load()
    mapping = origins(writers)
    fp = stamp(a)
    for name in ("forward_lab/extension.py", "results/forward-later.json"):
        fp[name] = digest((ROOT / name).read_bytes())
    for k, (i, arm) in enumerate(blocks(work, writers, a.model, a.repeat), 1):
        if not a.only or i in a.only:
            collect(a, next(t for t in work if t["case"] == i), arm, k, mapping, fp)


if __name__ == "__main__":
    main()
