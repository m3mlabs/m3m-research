"""Explanatory two-record reproductions for each observed loss on widening."""

import json
import re
import shlex
import tempfile
from pathlib import Path

from field_lab.history import digest, git
from native_lab.world import command, isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety

from .accumulation import PTR, check_read, pickup, seen
from .design import ROOT
from .endpoint import attempt
from .routes import hook, prepare
from .scope import parse
from .score import lines
from .workspace import CLI


def compare(repo, g, root, mirror, row, cell, ordered, policy):
    env = isolated(root)
    known = {}
    for w in ordered:
        g("checkout", "-qB", "main", w["commit"])
        message = PTR.format(slot=w["slot"], short=w["commit"][:11])
        assert digest(message.encode()) == w[policy]["tag"]
        spans = [parse(n) for n in w[policy]["registered"]]
        for name, _, _ in spans:
            p = repo / name
            assert p == p.resolve() and p.is_file()
            assert p.read_bytes() == git(mirror, "show", w["commit"] + ":" + name)
        assert attempt(repo, env, CLI, spans, message)
        known[message] = w["slot"]
    g("checkout", "-qB", "main", row["commit"])
    check_read(repo, env, cell)
    name = cell["path"]
    a, z = cell["start"], cell["end"]
    args = ["sed", "-n", f"{a},{z}p", name]
    detail = {}
    event = hook(
        repo, env, "loss-reproduction", shlex.join(args), command(repo, env, *args), detail=detail
    )
    assert event["rc"] == [0, 0]
    text = detail["read"]
    scope = f"{name}:{a}-{z}"
    at_end = text.splitlines()[-1] if text else ""
    return dict(
        id=row["id"],
        path=name,
        first=a,
        last=z,
        policy=policy,
        order=[w["slot"] for w in ordered],
        stored=len(known),
        startup=seen(detail["opening"], known),
        read=seen(text, known),
        lookup=pickup(repo, env, scope, known),
        omitted="not shown" in at_end,
        recommends="m3m lookup" in at_end,
        mentions_nearby=bool(re.search(r"[1-9]\d* on the lines read", at_end)),
        chars=len(text),
        sha=digest(text.encode()),
    )


def replay():
    views = [
        json.loads(line) for line in (ROOT / "paper/accumulation.jsonl").read_text().splitlines()
    ]
    mirrors = {n: path.resolve() for n, path, _ in repositories(RAW)}
    outputs = []
    for v in views:
        for r in v["readers"]:
            first = {s for x in r["first"]["probes"] for s in x["read"]}
            wider = {s for x in r["wider"]["probes"] for s in x["read"]}
            for lost in sorted(first - wider):
                i = next(j for j, x in enumerate(r["first"]["probes"]) if lost in x["read"])
                (retained,) = r["wider"]["probes"][i]["read"]
                pair = [w for w in v["writers"] if w["slot"] in (lost, retained)]
                assert len(pair) == 2
                files = {parse(span)[0] for w in v["writers"] for span in w["wider"]["spans"]}
                files.update(c["path"] for x in v["readers"] for c in x["cells"])
                mirror = mirrors[v["project"]]
                assert all(safety(mirror, x["commit"]) == "checked" for x in (r, *pair))
                with tempfile.TemporaryDirectory(prefix="paired-locations-") as folder:
                    root = Path(folder).resolve()
                    repo, g = prepare(root, mirror, files, pair[0]["commit"])
                    for p in ["first", "wider"]:
                        for sequence in [pair, list(reversed(pair))]:
                            out = compare(
                                repo,
                                g,
                                root / str(len(outputs)),
                                mirror,
                                r,
                                r["cells"][i],
                                sequence,
                                p,
                            )
                            outputs.append(dict(lost=lost, retained=retained, **out))
                            print(
                                r["id"],
                                p,
                                sequence[0]["slot"] == lost,
                                len(out["read"]),
                                out["omitted"],
                                flush=True,
                            )
    assert len(outputs) == 12
    lines(ROOT / "paper/contention.jsonl", outputs)


if __name__ == "__main__":
    replay()
