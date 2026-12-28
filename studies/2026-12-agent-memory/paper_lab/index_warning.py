"""Replay the loss of sensitivity at 1017 with one pointer in each fresh store."""

import argparse
import json
import tempfile
from functools import partial
from pathlib import Path

from field_lab.history import digest, git, show
from native_lab.world import isolated
from replay_lab.validate import safety
from review.citation_frame import PAPER
from review.move_sample import BINARY, TEXT

from .citation_review import invoke
from .collect import sha, write
from .endpoint import attempt
from .index_transition import MERGE, OLD
from .move_trial import follow, prior, summary
from .sequence import advance, checkout
from .xr_cases import MIRROR
from .xr_routes import at

SITES = {
    "test": (OLD, 762, 768, 802),
    "set_up": (OLD, 764, 764, 804),
    "code": (MERGE, 325, 325, 324),
    "comment": (MERGE, 326, 328, 325),
    "call": ("xarray/core/dataarray.py", 76, 76, 0),
    "method": ("xarray/core/variable.py", 88, 93, 0),
}


def source():
    rev = show(MIRROR, "rev-parse", "7084df0e")
    parent = show(MIRROR, "rev-parse", rev + "^")
    sites = {}
    for name, (file, lo, hi, new) in SITES.items():
        raw = git(MIRROR, "cat-file", "blob", parent + ":" + file)
        post = git(MIRROR, "cat-file", "blob", rev + ":" + file)
        local = at(raw, lo, hi)
        if new:
            current = at(post, new, new + hi - lo)
            assert current["sha"] == local["sha"]
        else:
            assert raw.splitlines()[lo - 1] not in post.splitlines()
            current = None
        sites[name] = dict(
            path=file, before=local, after=current, blob=digest(raw), now=digest(post)
        )
    old = show(MIRROR, "rev-parse", "a8974545")
    numbers = {}
    for label, ref, n in [
        ("origin", old, 150),
        ("later", show(MIRROR, "rev-parse", "dfdeef79"), 902),
    ]:
        a, b = (ref, rev) if label == "origin" else (rev, ref)
        assert show(MIRROR, "rev-parse", b + f"~{n}") == a
        numbers[label] = dict(head=ref, changes=n)
    first = git(MIRROR, "cat-file", "blob", old + ":" + OLD)
    assert at(first, 628, 634)["sha"] == sites["test"]["before"]["sha"]
    return dict(
        head=rev,
        parent=parent,
        selected=sites,
        bounds=numbers,
        binary=BINARY,
        early=at(first, 628, 634),
    )


def run(cli, root):
    data = source()
    before = data["parent"]
    after = data["head"]
    repo, g = checkout(root, MIRROR, dict(tree=safety(MIRROR, before), head=before))
    text = TEXT.format(base=before)
    actors = {}
    results = {}
    for key, spec in data["selected"].items():
        file = spec["path"]
        assert sha(repo / file) == spec["blob"]
        lo, hi = spec["before"]["start"], spec["before"]["end"]
        env = isolated(root / key)
        call = partial(invoke, cli, repo, env)
        item = attempt(repo, env, cli, [(file, lo, hi)], text)
        row = dict(written=bool(item))
        if item:
            uid = item["id"]
            assert call("confirm", uid, "--expect", item["token"])["tier"] == "confirmed"
            active = call("show", uid)
            assert active["reason"] == text
            (side,) = active["sides"]
            row.update(
                start=summary(side), adjusted=bool(item["adjusted"]), **prior(call, uid, file, lo)
            )
            actors[key] = (call, uid)
        results[key] = row
    advance(g, dict(tree=safety(MIRROR, after), head=after, parent=before))
    for key, (call, uid) in actors.items():
        spec = data["selected"][key]
        assert sha(repo / spec["path"]) == spec["now"]
        row = results[key]
        (side,) = call("show", uid)["sides"]
        row.update(end=summary(side), **follow(call, uid, before))
        if spec["after"]:
            check = prior(call, uid, spec["path"], spec["after"]["start"])
            assert check["before"] == row["after"]
            row["again"] = check["lookup"]
    assert not g("status", "--porcelain", "--untracked-files=no")
    return dict(data, observations=results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cli", type=Path, required=True)
    c = p.parse_args().cli.resolve()
    assert sha(c) == BINARY
    target = PAPER / "index-review.json"
    with tempfile.TemporaryDirectory(prefix="xarray-index-") as td:
        initial = run(c, Path(td).resolve())
    with tempfile.TemporaryDirectory(prefix="xarray-index-") as td:
        assert initial == run(c, Path(td).resolve())
    if target.exists():
        assert initial == json.loads(target.read_text())
    else:
        write(target, initial)
