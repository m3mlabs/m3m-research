"""Match archived language with exact, digest-checked, changed lines in a later review."""

import argparse
import re
import tempfile
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.repeat_terms import BINARY, P, frame, parse, sha

from .accumulation import PTR
from .attribution import HUNK
from .neighborhood import cli_call, point
from .projected_review import Workspace
from .score import lines
from .watch_drift import material


def corrections(repo, w, cli):
    locations = w["wider"]["registered"]
    n = w["wider"]["adjusted"]
    if not n:
        return locations
    msg = PTR.format(slot=w["slot"], short=w["commit"][:11])
    assert sha(msg) == w["wider"]["tag"]
    rev = w["commit"]
    with tempfile.TemporaryDirectory(prefix="review-location-") as tmp:
        desk = Workspace(Path(tmp).resolve(), repo)
        point(desk, rev)
        for name in sorted({parse(s)[0] for s in locations}):
            status, data = material(repo, rev, name)
            assert status == "ok" and data is not None
            p = desk.repo / name
            assert p.resolve() == p and p.is_relative_to(desk.repo)
            p.parent.mkdir(exist_ok=True, parents=True)
            with p.open("xb") as f:
                f.write(data)
        desk.command("read-tree", rev)
        answer = cli_call(desk, cli, "link", *locations, "--reason", msg, "--at", rev)
        assert answer and len(answer["adjusted"]) == n
        mem = cli_call(desk, cli, "show", answer["id"], "--at", rev)
        assert mem["reason"] == msg and len(mem["sides"]) == len(locations)
        assert all(s["resolution"] == "resolved" for s in mem["sides"])
        return sorted(f"{s['path']}:{s['start']}-{s['end']}" for s in mem["sides"])


def diff(repo, c, path):
    f = next(f for f in c["files"] if f["path"] == path)
    raw = git(
        repo,
        "--literal-pathspecs",
        "diff",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "-U0",
        c["parent"],
        c["head"],
        "--",
        path,
    )
    assert digest(raw) == f["diff"]
    start = HUNK.search(raw)
    pieces = (
        [s for s in raw[start.start() :].split(b"\n") if s.startswith((b"+", b"-"))]
        if start
        else []
    )
    removed = sum(s.startswith(b"-") for s in pieces)
    assert removed == f["deleted"]
    changed = b"\n".join(s[1:] for s in pieces)
    result = dict(
        file=path,
        diff=f["diff"],
        phrase=digest(changed),
        added=len(pieces) - removed,
        removed=removed,
    )
    return result, changed.decode(errors="replace").lower()


def sample(text):
    words = set(re.findall("[a-z_][a-z_0-9]{4,}", text.lower()))
    return dict(sha=sha(text), size=len(text), n=len(words)), words


def records(repo, w, registered, path):
    raw = git(repo, "cat-file", "blob", w["commit"] + ":" + path)
    content = raw.decode().split("\n")
    if not content[-1]:
        content.pop()
    ids = set()
    for location in registered:
        p, a, b = parse(location)
        if p == path:
            assert b <= len(content)
            ids.update(range(a - 1, b))
    assert ids
    return sample("\n".join(content[i] for i in sorted(ids)))


def run(cli):
    from .collect import sha as check_binary

    assert check_binary(cli) == BINARY
    repos = {n: r for n, r, _ in repositories(RAW)}
    earlier = {}
    sources = {}
    later = {}
    out = []
    for name, w, c, r, shared, sep in frame():
        repo = repos[name]
        k = w["id"]
        if k not in earlier:
            subject = (
                git(repo, "show", "-s", "--no-notes", "--format=%s", w["commit"])
                .decode(errors="replace")
                .rstrip("\n")
            )
            earlier[k] = *sample(subject), corrections(repo, w, cli)
        summary, subject_words, sites = earlier[k]
        parts = []
        heads = set()
        lineset = set()
        for path in shared:
            old = k, path
            new = c["id"], path
            if old not in sources:
                sources[old] = records(repo, w, sites, path)
            if new not in later:
                later[new] = diff(repo, c, path)
            summary_old, code = sources[old]
            summary_new, change = later[new]
            a = {term for term in subject_words if term in change}
            b = {term for term in code if term in change}
            parts.append(
                dict(**summary_new, code=summary_old, subject_hits=len(a), code_hits=len(b))
            )
            heads.update(a)
            lineset.update(b)
        out.append(
            dict(
                earlier=k,
                id=c["id"],
                cli=BINARY,
                registered=sites,
                subject=summary,
                files=parts,
                subject_hits=len(heads),
                code_hits=len(lineset),
            )
        )
        if len(out) % 400 == 0:
            print("Compared", len(out), flush=True)
    lines(P / "repeat-words.jsonl", out)
    print("Done", len(earlier), len(sources), len(later), len(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cli", type=Path, required=True)
    run(p.parse_args().cli.resolve())
