"""Index literal touches on pinned mainline histories without running any repository code."""

import argparse
from collections import defaultdict
from pathlib import Path

from field_lab.history import git
from replay_lab.links import source_path
from replay_lab.sources import RAW, repositories
from review.citation_history import MAX_PATHS, PAPER, build, limit, plan, production

from .collect import write
from .score import get, lines


def walk(repo, revs, latest, *, decode_errors="strict"):
    data = git(
        repo,
        "-c",
        "log.showSignature=false",
        "log",
        "--no-notes",
        "--no-decorate",
        "--first-parent",
        "--diff-merges=first-parent",
        "--no-renames",
        "--no-textconv",
        "--no-ext-diff",
        "--raw",
        "--no-abbrev",
        "--root",
        "-z",
        "--format=format:@%H%x00",
        revs[latest],
    )
    rows = iter(data.split(b"\0"))
    i = latest + 1
    changes = {}
    for entry in rows:
        if not entry:
            continue
        if entry.startswith(b"@"):
            if i <= latest:
                yield i, changes
            i -= 1
            assert i >= 0 and entry[1:].decode() == revs[i]
            changes = {}
        else:
            body = entry.removeprefix(b"\n")
            assert body.startswith(b":")
            old, new, lo, hi, kind = body[1:].decode().split()
            path = next(rows).decode(errors=decode_errors)
            assert kind in "AMDT" and path and path not in changes
            changes[path] = (old, new, lo, hi)
    assert i == 0
    yield i, changes


def sizes(repo, objects):
    if not objects:
        return {}
    batch = ("\n".join(sorted(objects)) + "\n").encode()
    raw = git(repo, "cat-file", "--batch-check", data=batch)
    result = {}
    for row in raw.decode().splitlines():
        oid, kind, size = row.split()
        assert kind == "blob"
        result[oid] = int(size)
    assert result.keys() == objects
    return result


def history(repo, job):
    name, revs, sources, traffic, reviews = job
    needed = sources | traffic | reviews
    sites = {}
    touches = defaultdict(list)
    objects = set()
    for i, changed in walk(repo, revs, max(reviews)):
        if i in needed:
            names = sorted(changed)
            assert all(bool(source_path(p)) == bool(production(p)) for p in names)
            code = [s for s in names if source_path(s)]
            details = {p: changed[p] for p in code[:MAX_PATHS]}
            for old, new, lo, hi in details.values():
                for mode, oid in [(old, lo), (new, hi)]:
                    if mode in {"100644", "100755"}:
                        objects.add(oid)
            sites[i] = names, code, details
        for path in changed:
            touches[path].append(i)
    blobs = sizes(repo, objects)
    paths = sorted(set().union(*(entry[0] for entry in sites.values())))
    positions = {p: i for i, p in enumerate(paths)}
    histories = [list(reversed(touches[p])) for p in paths]
    gathered = []
    for i, (files, code, details) in sorted(sites.items()):
        t = dict(
            pos=i,
            paths=[positions[p] for p in files],
            production=[positions[p] for p in code],
            files=[],
        )
        for p, (old, new, lo, hi) in details.items():
            left = [old, lo, blobs.get(lo, 0)]
            right = [new, hi, blobs.get(hi, 0)]
            t["files"].append([positions[p], left, right, limit(p, left, right)])
        if i in reviews:
            t["crosscheck"] = None
            if files:
                path = (code or files)[0]
                found = (
                    git(
                        repo,
                        "--literal-pathspecs",
                        "log",
                        "-5",
                        "--first-parent",
                        "--format=%H",
                        revs[i - 1],
                        "--",
                        path,
                    )
                    .decode()
                    .splitlines()
                )
                expected = [v for v in touches[path] if v < i][:5]
                assert found == [revs[v] for v in expected], (
                    name,
                    i,
                    path,
                    found,
                    [revs[v] for v in expected],
                )
                t["crosscheck"] = [positions[path], expected]
        gathered.append(t)
    return dict(
        project=name,
        tip=revs[-1],
        sources=sorted(sources),
        traffic=sorted(traffic),
        reviews=sorted(reviews),
        paths=paths,
        histories=histories,
        sites=gathered,
    )


def main(root):
    directory = root / "backrefs" / "history"
    directory.mkdir(parents=True, exist_ok=True)
    repos = {n: m for n, m, _ in repositories(RAW)}
    jobs = list(plan(build()[1]))
    output = []
    for n, j in enumerate(jobs, 1):
        name = j[0]
        destination = directory / (name.replace("/", "__") + ".json")
        if not destination.exists():
            write(destination, history(repos[name], j))
        d = get(destination)
        assert d["project"] == name
        output.append(d)
        print(n, "of", len(jobs), name, len(d["sites"]), "events", flush=True)
    lines(PAPER / "citation-history.jsonl", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    main(parser.parse_args().root.resolve())
