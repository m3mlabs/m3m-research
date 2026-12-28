"""Test missing destinations and restore literal competing matches in screened views."""

import argparse
import json
import re
from functools import partial
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from replay_lab.validate import normalized
from review.move_sample import BINARY

from .address_case import P, run
from .collect import sha
from .projected import BLOCK, MAX_BLOB
from .projected_review import blobid
from .score import lines


def matching(mirror, head, text):
    assert text.strip() and b"\0" not in text
    body = git(
        mirror, "grep", "--full-name", "-F", "-I", "--no-textconv", "-e", text.decode(), head
    )
    hits = set()
    for row in body.split(b"\n"):
        if not row:
            continue
        mark, path, s = row.split(b":", 2)
        assert mark.decode() == head
        if s == text:
            hits.add(path.decode())
    return sorted(hits)


def materialize(view, head, paths):
    extra = []
    if not paths:
        return extra
    assert paths.isdisjoint(view.names)
    for path in paths:
        assert re.fullmatch(r"[\w./@+ -]+", path) and not path.startswith(("/", "-"))
        assert all(p.strip() == p and normalized(p) not in BLOCK for p in path.split("/"))
    raw = git(view.mirror, "ls-tree", "-rz", "--full-tree", head, "--", *sorted(paths))
    actual = {}
    for row in raw.split(b"\0"):
        if not row:
            continue
        header, name = row.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        assert mode in ("100644", "100755") and kind == "blob"
        actual[name.decode()] = oid
    assert actual.keys() == paths
    for p, oid in sorted(actual.items()):
        f = view.repo / p
        assert f.resolve() == f and f.is_relative_to(view.repo)
        size = int(git(view.mirror, "cat-file", "-s", oid).strip())
        assert 0 <= size <= MAX_BLOB
        body = git(view.mirror, "cat-file", "blob", oid)
        assert len(body) == size and b"\0" not in body
        f.parent.mkdir(exist_ok=True, parents=True)
        with f.open("xb") as stream:
            stream.write(body)
        assert blobid(f.read_bytes()) == oid
        view.objects[p] = oid
        extra.append(dict(name=p, blob=oid, size=size))
    view.command(
        "update-index",
        "--no-skip-worktree",
        "-z",
        "--stdin",
        data=b"".join(p.encode() + b"\0" for p in sorted(paths)),
    )
    return extra


def add(case, view, cell):
    i = 1 if case["review"] > cell["pos"] else 2
    full, part = (case[k] for k in ("full", "projected"))
    saved = full[0]["registration"]["registered"]
    base = full[0]["head"]
    head = cell["head"]
    assert full[i]["head"] == head
    paths = set()
    conflicts = []
    for j, (x, y, site) in enumerate(
        zip(full[i]["visible"], part[i]["visible"], saved, strict=True)
    ):
        if x["found"]:
            paths.add(x["found"])
        if x["resolution"] == "ambiguous" and y["resolution"] != "ambiguous":
            p, t = site.rsplit(":", 1)
            lo, hi = map(int, t.split("-"))
            assert lo == hi
            v = git(view.mirror, "cat-file", "blob", base + ":" + p).split(b"\n")[lo - 1]
            hits = matching(view.mirror, head, v)
            conflicts.append(dict(index=j, site=site, key=digest(v), matches=hits))
            paths.update(hits)
    return dict(competing=conflicts, added=materialize(view, head, paths - view.names))


def perform(cli):
    assert sha(cli) == BINARY
    mirrors = {n: p.resolve() for n, p, _ in repositories(RAW)}
    records = []
    for c in map(json.loads, (P / "projected-moves.jsonl").read_text().splitlines()):
        if c["extend"] and c["extend"][2]["visible"] == c["full"][2]["visible"]:
            continue
        name = c["project"]
        result = run(
            mirrors[name],
            "advance",
            name,
            c["source"],
            c["review"],
            {},
            cli,
            "supplement",
            details=True,
            overlay=partial(add, c),
        )
        print(
            name,
            c["source"],
            c["review"],
            [c["full"][i]["visible"] == result[i]["visible"] for i in (1, 2)],
            result[2]["returned"] == c["full"][2]["returned"],
            flush=True,
        )
        records.append(dict(project=name, source=c["source"], review=c["review"], result=result))
    assert len(records) == 13
    lines(P / "competing.jsonl", records)
    name = "pydata/xarray"
    mirror = mirrors[name]
    result = run(mirror, "advance", name, 4601, 4992, {}, cli, "objects", details=True)
    xr = inspect(mirror, result)
    print("Xarray", [(r.get("returned"), r.get("visible") == r.get("committed")) for r in result])
    lines(
        P / "competing-hit.jsonl",
        [dict(project=name, source=4601, review=4992, result=result, statements=xr)],
    )


def inspect(mirror, result):
    spans = [
        (1, "doc/whats-new.rst", 1036, 1036, "preserved by default"),
        (1, "xarray/tests/test_dataarray.py", 5514, 5522, "expected0.attrs = self.attrs"),
        (1, "xarray/computation/computation.py", 1020, 1023, "res.attrs = index.attrs"),
        (
            2,
            "xarray/computation/computation.py",
            1029,
            1031,
            "dict(coord.attrs) if keep_attrs else {}",
        ),
        (2, "xarray/tests/test_dataarray.py", 5517, 5531, "self.coord_attrs"),
    ]
    out = []
    for i, path, start, end, phrase in spans:
        head = result[i]["head"]
        raw = git(mirror, "cat-file", "blob", head + ":" + path)
        lines = raw.splitlines(keepends=True)[start - 1 : end]
        assert len(lines) == end - start + 1 and phrase.encode() in b"".join(lines)
        out.append(
            dict(
                head=head,
                path=path,
                start=start,
                end=end,
                file=digest(raw),
                span=digest(b"".join(lines)),
            )
        )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cli", type=Path, required=True)
    perform(p.parse_args().cli.resolve())
