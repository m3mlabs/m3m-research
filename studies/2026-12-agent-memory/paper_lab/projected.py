"""Repeat affected schedules with only verified regular files and no checkout."""

import argparse
import json
import re
from pathlib import Path

from field_lab.history import git
from replay_lab.audit import EMBEDDED
from replay_lab.sources import RAW, repositories
from replay_lab.validate import normalized
from review.advance import PAPER
from review.advance import read as newer
from review.advance_frame import frame, projects
from review.citation_history import MAX_BLOB, build, index_projects, production
from review.citation_history import read as older
from review.citation_store import screen, stored
from review.move_sample import BINARY

from .citation_history import sizes
from .citation_review import proposal
from .collect import sha, write
from .packets import tag
from .score import get, lines

BLOCK = {normalized(k.decode()) for k in EMBEDDED} | {
    ".git",
    ".m3m",
    ".gitconfig",
    ".gitmodules",
    ".gitignore",
    ".gitattributes",
    ".",
    "..",
    "",
}
COUNT = {"advance": 29, "citation": 10}


def admissible(path):
    return bool(
        re.fullmatch(r"[\w./@+ -]+", path)
        and not path.startswith(("/", "-"))
        and all(p.strip() == p and normalized(p) not in BLOCK for p in path.split("/"))
        and production(path)
        and len(path.encode()) < 900
    )


def admit(paths):
    mapping = {}
    for path in paths:
        if not admissible(path):
            return False
        parts = path.split("/")
        for i in range(1, len(parts) + 1):
            p = "/".join(parts[:i])
            if mapping.setdefault(normalized(p), p) != p:
                return False
    return True


def nomination(repo, cal, site, event):
    if not event["write"]:
        return {}
    return proposal(repo, cal, site, event)


def material(repo, head, paths, known):
    assert re.fullmatch("[a-f0-9]{40}", head)
    if not admit(paths):
        return "special_name", {}, 0
    pending = {k.encode() for k in paths}
    tree = git(repo, "ls-tree", "-rz", "--full-tree", head)
    selected = {}
    for row in tree.split(b"\0"):
        if not row:
            continue
        meta, name = row.split(b"\t", 1)
        if name not in pending:
            continue
        pending.remove(name)
        mode, kind, h = meta.decode("ascii").split()
        if kind != "blob" or mode not in ("100644", "100755"):
            return "unsafe_link", {}, 0
        assert re.fullmatch("[a-f0-9]{40}", h)
        selected[name.decode()] = h
        if not pending:
            break
    more = set(selected.values()) - known.keys()
    known.update(sizes(repo, more))
    if any(known[h] > MAX_BLOB for h in selected.values()):
        return "special_name", {}, 0
    return "checked", selected, sum(known[h] for h in selected.values())


def key(data):
    return tag(json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":")))


def inspect(repo, cal, sites, original):
    known = {}
    paths = set()
    found = []
    for initial in original["rows"]:
        event = {k: initial[k] for k in ("pos", "head", "parent", "read", "write")}
        part = nomination(repo, cal, sites.get(event["pos"]), event)
        if initial["tree"] == "checked":
            assert all(initial[k] == v for k, v in part.items())
        added = {v[0] for v in part.get("spans", [])}
        status, selected, size = material(repo, event["head"], paths | added, known)
        if status == "checked":
            assert added <= selected.keys()
            paths.update(added)
        event.update(
            tree=status,
            original=initial["tree"],
            eligible=len(paths),
            present=len(selected),
            projected_bytes=size,
            signature=key(selected),
        )
        if status == "checked":
            event.update(part)
        found.append(event)
    return dict(project=cal["project"], rows=found)


def controls():
    assert not admit({"a/../run.py"}) and not admit({"/etc/path.py"})
    assert not admit({"a/.CODEX/foo.py"}) and not admit({".git/hooks/x.py"})
    assert not admit({"code/a.py", "Code/a.py"}) and not admit({"ok\nabc.ts"})
    assert not admit({"tests/file.py"}) and not admit({"name.ts/./name.ts"})
    assert admit({"src/my code/run.py", "org/A.kt"})


def each(label):
    stream = projects(frame()) if label == "advance" else index_projects(build()[1])
    previous = newer if label == "advance" else older
    old = {m["project"]: m for m in previous("screen")}
    number = 0
    for c, s, r in stream:
        initial = old.pop(c["project"])
        screen(c, s, r, initial)
        if all(v["tree"] == "checked" for v in initial["rows"]):
            continue
        number += 1
        yield c, s, r, initial
    assert number == COUNT[label] and not old


def collect(parent, label, cmd, cli):
    controls()
    root = parent / "projected" / label / cmd
    repos = {n: m.resolve() for n, m, _ in repositories(RAW)}
    dest = []
    if cmd == "review":
        assert cli and sha(cli) == BINARY
        print("Verified optimized CLI", BINARY, flush=True)
        inventory = iter(
            map(json.loads, (PAPER / f"projected-{label}-screen.jsonl").read_text().splitlines())
        )
    for i, (cal, sites, revs, old) in enumerate(each(label), 1):
        name = cal["project"]
        path = root / name.replace("/", "__")
        path.mkdir(exist_ok=True, parents=True)
        f = path / "data.json"
        if cmd == "review":
            job = next(inventory)
            screen(cal, sites, revs, job)
        if not f.exists():
            if cmd == "screen":
                value = inspect(repos[name], cal, sites, old)
            else:
                from .projected_review import replay

                value = replay(path, repos[name], cal, job, cli)
            write(f, value)
        v = get(f)
        if cmd == "screen":
            screen(cal, sites, revs, v)
        else:
            stored(cal, sites, revs, job, v)
        print(cmd, label, i, COUNT[label], name, len(v["rows"]), flush=True)
        dest.append(f)
    if cmd == "review":
        assert not list(inventory)
    lines(PAPER / f"projected-{label}-{cmd}.jsonl", (get(f) for f in dest))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["screen", "review"])
    p.add_argument("set", choices=list(COUNT))
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cli", type=Path)
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    collect(a.root.resolve(), a.set, a.action, a.cli.resolve() if a.cli else None)
