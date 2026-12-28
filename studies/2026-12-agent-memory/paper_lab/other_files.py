"""Recover anonymous path timelines from mainline Git objects and check final trees."""

import argparse
import re
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER, histories
from review.citation_history import production

from .advance import test_path
from .citation_history import walk
from .collect import write
from .score import get, lines

MODES = ("000000", "100644", "100755", "120000", "160000")


def mode(s):
    return MODES.index(s)


def check_tip(repo, tip, pending):
    tree = git(repo, "ls-tree", "--full-tree", "-r", "-z", tip)
    names = set()
    for row in tree.split(b"\0"):
        if not row:
            continue
        head, name = row.split(b"\t", 1)
        m, kind, oid = head.decode().split()
        assert kind == ("commit" if m == "160000" else "blob")
        path = name.decode("utf-8", errors="surrogateescape")
        assert pending[path] == (m, oid)
        assert path not in names
        names.add(path)
    assert names == pending.keys()
    return digest(tree)


def collect(project, repo):
    ids = [v[0] for v in project["events"]]
    commits = [None] * len(ids)
    seen = {}
    current = {}
    absent = ("000000", "0" * 40)
    # Traverse backward and verify object identity across each interval without retaining blobs.
    tip = {}
    for i, changed in walk(repo, ids, len(ids) - 1, decode_errors="surrogateescape"):
        operations = []
        for path, (old, new, left, right) in changed.items():
            if path not in seen:
                seen[path] = digest(path.encode("utf-8", errors="surrogateescape"))
                if new != "000000":
                    current[path] = tip[path] = (new, right)
            assert current.get(path, absent) == (new, right)
            if old == "000000":
                assert left == absent[1]
                current.pop(path)
            else:
                current[path] = (old, left)
            operations.append((path, 5 * mode(old) + mode(new)))
        commits[i] = operations
    assert not current and None not in commits
    check = check_tip(repo, ids[-1], tip)
    chronological = sorted(seen, key=seen.get)
    assert len(set(seen.values())) == len(seen)
    index = {p: n for n, p in enumerate(chronological)}
    changes = [sorted(25 * index[p] + code for p, code in items) for items in commits]
    tags = []
    for p in chronological:
        invalid = bool(re.search(r"[\udc80-\udcff]", p))
        tags.append(int(production(p)) + 2 * int(test_path(p)) + 4 * int(invalid))
    return dict(
        project=project["project"],
        tip=ids[-1],
        check=check,
        final=sorted(5 * index[p] + mode(m) for p, (m, _) in tip.items()),
        paths=[seen[p] for p in chronological],
        tags=tags,
        changes=changes,
    )


def run(root):
    cache = root / "other-files"
    cache.mkdir(exist_ok=True)
    repos = {name: (repo, tip) for name, repo, tip in repositories(RAW)}
    contents = []
    for n, project in enumerate(histories(), 1):
        name = project["project"]
        repo, tip = repos.pop(name)
        assert project["events"][-1][0] == tip
        path = cache / (name.replace("/", "__") + ".json")
        if not path.exists():
            write(path, collect(project, repo))
        d = get(path)
        assert (
            d["project"] == name and d["tip"] == tip and len(d["changes"]) == len(project["events"])
        )
        contents.append(d)
        if n % 13 == 0:
            lines(PAPER / f"other-files-{n // 13}.jsonl", contents)
            contents = []
        print("Checked", n, "of 78", flush=True)
    assert not contents and not repos and n == 78


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    run(p.parse_args().root.resolve())
