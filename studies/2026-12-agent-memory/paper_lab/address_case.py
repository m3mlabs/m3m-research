"""Replay a single disputed review in three independent local views."""

import argparse
import json
import tempfile
from functools import partial
from pathlib import Path

from native_lab.world import isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety
from review.move_sample import BINARY

from .change_review import P
from .citation_review import invoke, register
from .collect import sha
from .move_trial import summary
from .projected import key, material
from .projected_review import Workspace
from .score import stable
from .sequence import advance, checkout


def screen(label, name):
    entries = map(json.loads, (P / f"projected-{label}-screen.jsonl").read_text().splitlines())
    return next(v["rows"] for v in entries if v["project"] == name)


def run(
    mirror,
    label,
    name,
    writer,
    reader,
    destinations,
    cli,
    mode,
    *,
    details=False,
    overlay=None,
    diagnose=None,
):
    with tempfile.TemporaryDirectory(prefix="compare-move-") as folder:
        root = Path(folder).resolve()
        view = Workspace(root, mirror) if mode != "full" else None
        trace = []
        all_paths = set()
        reference = {}
        for cell in screen(label, name):
            i = cell["pos"]
            if cell["tree"] == "checked":
                all_paths.update(p for p, *_ in cell.get("spans", []))
            if i not in (writer, reader - 1, reader):
                continue
            assert cell["tree"] == "checked"
            assert safety(mirror, cell["head"]) == cell["original"]
            if mode == "objects":
                assert view is not None and overlay is None and cell["original"] == "embedded"
            else:
                assert cell["original"] == "checked"
            event = dict(pos=i, head=cell["head"])
            trace.append(event)
            if view is None:
                if i == writer:
                    env = isolated(root / "session")
                    repo, g = checkout(root, mirror, cell)
                else:
                    advance(g, cell)
            else:
                repo, env = view.repo, view.home
                view.names = set(all_paths)
                if mode == "extend" and i != writer:
                    extra = destinations[i] if details else destinations
                    assert set(extra).isdisjoint(view.names)
                    view.names.update(extra)
                    state, selected, n = material(mirror, cell["head"], view.names, view.known)
                    assert state == "checked" and all(d in selected for d in extra)
                    cell = dict(
                        cell,
                        signature=key(selected),
                        projected_bytes=n,
                        eligible=len(view.names),
                        present=len(selected),
                    )
                view.visit(cell)
                event.update(paths=cell["present"], signature=cell["signature"])
                if overlay and i != writer:
                    assert mode == "supplement" and cell["original"] == "checked"
                    event["supplement"] = overlay(view, cell)
            call = partial(invoke, cli, repo, env)
            if i == writer:
                reason, entry = register(name, mirror, repo, env, cell, cli, receipt=reference)
                assert entry["written"]
                event["registration"] = entry
                continue
            if i == reader - 1:
                result = call("drift", "--all", "--max-rows", "all")
                found = [m for g in result["groups"] for m in g["raises"]]
            else:
                result = call("review", "HEAD^1..HEAD", "--max-rows", "all")
                assert result["selection"]["base"] == trace[-2]["head"]
                found = result["mems"]
            assert len(found) <= 1
            event["returned"] = bool(found)
            if found:
                (m,) = found
                assert m["reason"] == reason and m["tier"] == "confirmed"
                event["sides"] = [summary(s) for s in m["sides"]]
                if i == reader:
                    event.update(raised="raises" in m["sections"], unchanged=m["content_unchanged"])
            if details:
                for check, args in [("visible", []), ("committed", ["--at", cell["head"]])]:
                    shown = call("show", reference["id"], *args)
                    assert shown["reason"] == reason and shown["tier"] == "confirmed"
                    event[check] = [summary(s) for s in shown["sides"]]
            if i == reader and diagnose:
                assert mode == "objects"
                event["analysis"] = diagnose(view, cell, call, reference["id"])
        assert len(trace) == 3
    return trace


def main(cli, name, label, source, target, add):
    assert sha(cli) == BINARY
    repo = next(path.resolve() for n, path, _ in repositories(RAW) if name == n)
    views = {
        k: run(repo, label, name, source, target, add, cli, k)
        for k in ["full", "projected", "extend"]
    }
    result = dict(project=name, source=source, review=target, add=add, views=views)
    diff = []
    for row in (1, 2):
        f, p, a = [views[k][row] for k in views]
        if f["returned"] and p["returned"] and a["returned"]:
            for i, tt in enumerate(zip(*(v["sides"] for v in (f, p, a)), strict=True)):
                if tt.count(tt[0]) != len(tt):
                    diff.append((row, i, tt))
    print(name, target, diff)
    stable(
        P / f"address-case-{label}-{target}.json",
        json.dumps(result, sort_keys=True, indent=2) + "\n",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--project", default="pydata/xarray")
    p.add_argument("--label", default="citation", choices=["citation", "advance"])
    p.add_argument("--source", type=int, default=3952)
    p.add_argument("--review", type=int, default=4380)
    p.add_argument("--add", nargs="+", default=["xarray/computation/weighted.py"])
    a = p.parse_args()
    main(a.cli.resolve(), a.project, a.label, a.source, a.review, a.add)
