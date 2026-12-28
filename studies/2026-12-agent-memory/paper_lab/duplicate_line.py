"""Repeat an Xarray review with two other spellings of the same assignment."""

import argparse
import ast
import json
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.move_sample import BINARY

from .address_case import P, run
from .collect import sha
from .move_trial import summary
from .score import lines


def diagnose(view, cell, call, uid):
    assert cell["pos"] == 4992
    name = "xarray/computation/computation.py"
    assert name in view.objects
    f = view.repo / name
    assert f.is_file() and f.resolve() == f
    original = f.read_bytes()
    assert original == git(view.mirror, "cat-file", "blob", cell["head"] + ":" + name)
    plain = b"        keep_attrs = _get_keep_attrs(default=True)\n"
    compact = plain.replace(b" = ", b"=")
    parens = plain.replace(b" = ", b" = (").replace(b")\n", b"))\n")
    parts = original.splitlines(keepends=True)
    assert [i for i, t in enumerate(parts, 1) if t == plain] == [789, 1001]
    tree = ast.dump(ast.parse(original))
    out = []
    for label, t in [
        ("unchanged", plain),
        ("spaces", compact),
        ("parentheses", parens),
        ("restore", plain),
    ]:
        pieces = parts.copy()
        pieces[1000] = t
        content = b"".join(pieces)
        assert ast.dump(ast.parse(content)) == tree
        if label != "unchanged":
            f.write_bytes(content)
        assert f.read_bytes() == content
        report = call("review", "HEAD^1..HEAD", "--max-rows", "all")
        assert report["selection"]["base"] == cell["parent"]
        selection = digest(json.dumps(report["selection"], sort_keys=True).encode())
        members = report["mems"]
        assert len(members) <= 1 and all(v["id"] == uid for v in members)
        state = [summary(v) for v in call("show", uid)["sides"]]
        if members:
            assert members[0]["sections"] == ["raises"]
            assert state == [summary(v) for v in members[0]["sides"]]
        out.append(
            dict(
                label=label,
                body=digest(content),
                spelling=digest(t),
                tree=digest(tree.encode()),
                selection=selection,
                returned=bool(members),
                sides=state,
            )
        )
    assert original == f.read_bytes()
    return out


def main(cli):
    assert sha(cli) == BINARY
    case = json.loads((P / "competing-hit.jsonl").read_text())
    name = case["project"]
    repo = next(p.resolve() for n, p, _ in repositories(RAW) if n == name)
    results = []
    for rep in (1, 2):
        events = run(
            repo, "advance", name, 4601, 4992, {}, cli, "objects", details=True, diagnose=diagnose
        )
        values = events[2].pop("analysis")
        assert events == case["result"]
        results.append(dict(repeat=rep, head=events[2]["head"], trials=values))
        print(
            rep,
            [
                (r["label"], r["returned"], r["sides"][2]["resolution"], r["sides"][2]["start"])
                for r in values
            ],
        )
    lines(P / "duplicate-line.jsonl", results)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cli", type=Path, required=True)
    main(p.parse_args().cli.resolve())
