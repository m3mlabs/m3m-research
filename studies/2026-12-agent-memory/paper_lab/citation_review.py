"""Check the historical trees and review earlier code pointers in one local store per project."""

import argparse
import json
import subprocess
import tempfile
import time
from collections import Counter
from functools import partial
from pathlib import Path

from field_lab.history import git
from native_lab.world import isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety
from review.citation_history import PAPER, build, index_projects, read

from .accumulation import install
from .change_review import review
from .collect import sha, write
from .packets import tag
from .routes import windows
from .score import get, lines
from .sequence import advance, checkout
from .workspace import CLI

BINARY = "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
WAIT = 1800


def invoke(cli, repo, env, *args):
    # The original 45-second process guard interrupted Argo review.
    started = time.monotonic()
    child = subprocess.run(
        [cli, *args, "--json"], cwd=repo, env=env, capture_output=True, text=True, timeout=WAIT
    )
    if child.returncode:
        raise RuntimeError(child.stderr[:400])
    seconds = time.monotonic() - started
    if seconds > 15:
        print(args[0], "elapsed", round(seconds, 2), "s", flush=True)
    return json.loads(child.stdout)


def schedule(cal, revs):
    roles = Counter(cal["reviews"])
    roles.update(i - 1 for i in cal["reviews"])
    writers = set(cal["sources"]) | set(cal["traffic"])
    for i in sorted(roles.keys() | writers):
        yield dict(
            pos=i,
            head=revs[i],
            parent=revs[i - 1] if i else "",
            write=i in writers,
            read=i in cal["reviews"],
        )


def proposal(repo, cal, site, revision):
    paths = cal["paths"]
    valid = []
    omissions = []
    if revision["pos"]:
        for p, _, new, reason in site["files"]:
            if reason != "ok" or new[0] == "000000":
                continue
            raw = git(repo, "cat-file", "blob", new[1])
            assert len(raw) == new[2]
            try:
                raw.decode("utf-8")
            except UnicodeDecodeError:
                omissions.append([p, "encoding"])
                continue
            if b"\0" in raw:
                omissions.append([p, "binary"])
                continue
            valid.append(paths[p])
    candidates = windows(repo, dict(paths=valid, landing=revision["head"]))
    spans = [list(a) for a in candidates[:8]]
    return dict(omit=omissions, blocks=len(candidates), spans=spans)


def inspect(directory, repo, cal, sites, revs):
    dest = directory / "tree"
    dest.mkdir(exist_ok=True, parents=True)
    queue = list(schedule(cal, revs))
    results = []
    for n, job in enumerate(queue, 1):
        path = dest / (job["head"] + ".json")
        if path.exists():
            row = get(path)
            assert all(row[k] == v for k, v in job.items())
        else:
            try:
                status = safety(repo, job["head"])
            except UnicodeDecodeError:
                status = "encoding"
            row = dict(**job, tree=status)
            if job["write"] and status == "checked":
                row.update(proposal(repo, cal, sites[job["pos"]], job))
            write(path, row)
        results.append(row)
        if n % 100 == 0:
            print(cal["project"], "screen", n, "of", len(queue), flush=True)
    return dict(project=cal["project"], rows=results)


def register(name, mirror, repo, env, row, cli, *, receipt=None):
    # Preserve selection membership only in the outer schedule.
    slot = tag("release|" + name + "|" + row["head"])[:16]
    loc = [tuple(item) for item in row["spans"]]
    entry = {}
    msg, trace = install(
        repo,
        env,
        mirror,
        dict(slot=slot, commit=row["head"]),
        loc,
        client=cli,
        timeout=WAIT,
        receipt=entry,
    )
    if trace["written"]:
        # The successful link itself supplies the token, as in change_review.py.
        assert entry["tier"] == "proposed"
        check = invoke(cli, repo, env, "show", entry["id"])
        assert check["reason"] == msg and check["token"] == entry["token"]
        assert check["id"] == entry["id"] and check["tier"] == "proposed"
        done = invoke(cli, repo, env, "confirm", entry["id"], "--expect", entry["token"])
        assert done["id"] == entry["id"] and done["tier"] == "confirmed"
        if receipt is not None:
            receipt["id"] = entry["id"]
    return msg, dict(**trace, slot=slot)


def evaluate(directory, mirror, cal, screen, cli):
    name = cal["project"]
    dest = directory / "items"
    dest.mkdir(exist_ok=True, parents=True)
    chronological = screen["rows"]
    targets = {r["pos"]: r for r in chronological}
    output = []
    saved = {}
    checked = [r for r in chronological if r["tree"] == "checked"]
    call = partial(invoke, cli)
    with tempfile.TemporaryDirectory(prefix="historical-citation-") as tmp:
        root = Path(tmp).resolve()
        env = isolated(root / "patient")
        if checked:
            repo, g = checkout(root, mirror, checked[0])
            current = checked[0]["pos"]

            def visit(r):
                nonlocal current
                assert r["tree"] == "checked" and r["pos"] >= current
                if r["pos"] != current:
                    advance(g, r)
                    current = r["pos"]

        for n, row in enumerate(chronological, 1):
            pos = row["pos"]
            if not row["read"] and not row["write"]:
                continue
            r = dict(pos=pos, available=len(saved))
            if row["read"] and row["tree"] == targets[pos - 1]["tree"] == "checked":
                visit(targets[pos - 1])
                d = call(repo, env, "drift", "--all", "--max-rows", "all")
                r["pending"] = sorted(
                    {saved[m["reason"]] for group in d["groups"] for m in group["raises"]}
                )
                visit(row)
                seen = review(repo, env, row["parent"], "confirmed", saved, call=call)
                r["alerts"] = [dict(pos=k, **v) for k, v in sorted(seen.items())]
            if row["write"] and row["tree"] == "checked":
                if row["spans"]:
                    visit(row)
                    msg, entry = register(name, mirror, repo, env, row, cli)
                    if entry["written"]:
                        assert msg not in saved
                        saved[msg] = pos
                    r["entry"] = entry
            path = dest / (row["head"] + ".json")
            before = directory.parent / "review" / "items" / path.name
            if before != path and before.exists():
                assert get(before) == r, ("Conflicting return", name, row["head"])
            if path.exists():
                assert get(path) == r
            else:
                write(path, r)
            output.append(r)
            if len(output) % 50 == 0:
                print(name, n, "of", len(chronological), "linked", len(saved), flush=True)
        if checked:
            assert not g("status", "--porcelain", "--untracked-files=no")
    return dict(project=name, rows=output)


def run(root, phase, only, cli=CLI, digest=BINARY):
    mirrors = {n: m.resolve() for n, m, _ in repositories(RAW)}
    directory = root / "backrefs" / (phase if digest == BINARY else "review-" + digest)
    directory.mkdir(exist_ok=True, parents=True)
    if phase == "review":
        assert sha(cli) == digest
        print("Checked CLI", digest)
        screened = {t["project"]: t for t in read("screen")}
    result = []
    for i, (cal, sites, revs) in enumerate(index_projects(build()[1]), 1):
        name = cal["project"]
        if only and name not in only:
            continue
        f = directory / (name.replace("/", "__") + ".json")
        if not f.exists():
            if phase == "screen":
                out = inspect(directory, mirrors[name], cal, sites, revs)
            else:
                selection = screened[name]
                for actual, expected in zip(selection["rows"], schedule(cal, revs), strict=True):
                    assert all(actual[k] == v for k, v in expected.items())
                out = evaluate(directory, mirrors[name], cal, selection, cli)
            write(f, out)
        record = get(f)
        assert record["project"] == name
        result.append(record)
        print(i, "of 50", name, phase, len(record["rows"]), "events", flush=True)
    if only:
        assert len(only) == len(result)
    else:
        assert len(result) == 50
        lines(PAPER / ("citation-" + phase + ".jsonl"), result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["screen", "review"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--only", nargs="+")
    p.add_argument("--optimized", type=Path)
    p.add_argument("--checksum")
    a = p.parse_args()
    if a.optimized:
        assert a.phase == "review" and a.checksum and a.checksum != BINARY
        run(a.root.resolve(), a.phase, a.only, a.optimized.resolve(), a.checksum)
    else:
        assert not a.checksum
        run(a.root.resolve(), a.phase, a.only)
