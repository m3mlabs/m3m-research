"""Replay real CLI lookup at two file scopes. Record only complete normalized hits."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.file_followup import compare, schedules
from review.syntax import recode

from .accumulation import check_read, pickup
from .collect import sha, write
from .predict_replay import CLI, SOURCE, run
from .prospective import P, instructions, record, tag
from .score import get, lines
from .syntax import changes


def probes(repo, env, book, cells):
    out = []
    if not book:
        return out
    for c in cells:
        check_read(repo, env, c)
        path = c["path"]
        scope = f"{path}:{c['start']}-{c['end']}"
        out.append(dict(region=pickup(repo, env, scope, book), file=pickup(repo, env, path, book)))
    return out


def replay(folder):
    assert sha(CLI) == "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
    authors, _, _, scores, _, _ = recode()
    choices = {k: instructions(folder, r) for k, r in authors.items()}
    extra = changes(folder)
    books = {"original": choices, "expanded": {**choices, **extra}}
    num = []
    for k, (site, text) in books["expanded"].items():
        if site is not None:
            assert tag(text) == scores[k]["message"]
            reason = record(authors[k], text)
            num.append(dict(id=k, chars=len(reason), sha=tag(reason)))
    assert len(num) == 29
    lines(P / "file-lengths.jsonl", num)
    mirrors = {n: p.resolve() for n, p, _ in repositories(RAW)}
    ready = {z["project"]: z for z in map(json.loads, SOURCE.read_text().splitlines())}
    jobs = list(schedules())
    target = folder / "files"
    target.mkdir(exist_ok=True)

    def sample(job):
        mode, name, ref = job
        x = ready[name]
        path = target / (mode + "-" + name.replace("/", "__") + ".json")
        selected = books[mode]
        sig = tag(json.dumps([selected[w["id"]] for w in x["writers"]]))
        if not path.exists():
            observed = run(x, mirrors[name], authors, selected, probe=probes)
            write(path, dict(data=observed, inputs=sig))
        saved = get(path)
        assert saved["inputs"] == sig
        observed = saved["data"]
        assert all(observed[k] == ref[k] for k in ("writers", "project"))
        assert len(observed["readers"]) == len(ref["readers"])
        for a, b in zip(observed["readers"], ref["readers"]):
            assert all(a[k] == b[k] for k in ("id", "cells", "index", "commit"))
        compact = dict(
            mode=mode,
            project=name,
            writers=tag(json.dumps(observed["writers"], sort_keys=True)),
            readers=[
                {k: r[k] for k in ("id", "commit", "chosen", "first")} for r in observed["readers"]
            ],
        )
        compare(compact, ref)
        print("Checked", mode, name, flush=True)
        return compact

    with ThreadPoolExecutor(max_workers=2) as pool:
        trials = list(pool.map(sample, sorted(jobs, key=lambda t: -len(t[2]["readers"]))))
    lines(P / "file-pickup.jsonl", sorted(trials, key=lambda t: (t["mode"], t["project"])))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path("../predict"))
    args = cli.parse_args()
    replay(args.root)
