"""C. Compare exactly the same maintained explanations as records and comments."""

import argparse
import ast
import contextlib
import json
import os
from pathlib import Path
from random import Random

from native_lab.world import trial

from .budget import guard
from .collect import allocate, completed, fingerprint, receipt
from .design import ROOT, plan
from .history import SCHEMA, archive, background, briefing, digest, reasons, sources
from .score import lines
from .workspace import CLI, lookup, place, refresh, step, write_initial

SEALS = ROOT / "paper/same-seals.jsonl"


def order():
    rng = Random(689411)
    cohort = [c for c in plan() if c["lapse"]]
    assert len(cohort) == 64
    rng.shuffle(cohort)
    for c in cohort:
        pair = ["linked", "inline"]
        rng.shuffle(pair)
        yield c, pair


def annotated(c, version):
    raw = sources(c)[0][SCHEMA].splitlines()
    for n, note in enumerate(reasons(c, version), 3):
        assert "  # " in raw[n] and "\n" not in note
        raw[n] += "  | " + note
    return "\n".join(raw) + "\n"


def assert_memory(c, w, arm, version):
    expected = reasons(c, version) if arm == "linked" else []
    if sorted(r["reason"] for r in lookup(w)) != sorted(expected):
        raise ValueError("Wrong record history")


@contextlib.contextmanager
def build(c, arm, worklog):
    assert arm in {"linked", "inline"}
    files, mid, final = sources(c)
    with trial(CLI, None, files, background(c)) as w:
        w.git("config", "gc.auto", "0")
        w.git("config", "maintenance.auto", "false")
        w.git("switch", "main")
        w.env["GIT_AUTHOR_DATE"] = w.env["GIT_COMMITTER_DATE"] = "2026-07-31T12:00:00Z"
        if arm == "inline":
            place(w.repo, {SCHEMA: annotated(c, 0)})
            # July and October can have the same byte count. Git can miss a
            # same-second edit if both receive place()'s fixed December mtime.
            os.utime(w.repo / SCHEMA, (1785499200, 1785499200))
            w.git("add", "--", SCHEMA)
        w.git("commit", "--allow-empty", "-qm", "docs: close the July account review")
        ids = write_initial(w, c) if arm == "linked" else []
        assert_memory(c, w, arm, 0)
        step(w, "2026-08-18", mid, "feat: hand off account routing and batch delivery")
        if arm == "inline":
            final[SCHEMA] = annotated(c, 1)
        step(w, "2026-11-03", final, "docs: record production review and replay policy")
        if ids:
            refresh(w, c, ids)
        w.git("switch", "-qc", "delivery/december")
        step(w, "2026-12-01", worklog, "chore: refresh local integration archive")
        w.head = w.git("rev-parse", "HEAD").strip()
        if w.git("show", "HEAD:" + SCHEMA) != (w.repo / SCHEMA).read_text():
            raise ValueError("Commit does not match the final checkout")
        assert_memory(c, w, arm, 1)
        yield w


def check(w, c, arm):
    source = sources(c)[0][SCHEMA]
    snapshots = []
    versions = []
    revisions = w.git("rev-list", "--reverse", "HEAD").splitlines()
    for v, rev in zip([None, 0, 0, 1, 1], revisions, strict=True):
        entries = w.git("ls-tree", "-r", "-z", rev).split("\0")
        other = [x for x in entries if x and x.partition("\t")[2] != SCHEMA]
        program = w.git("show", f"{rev}:{SCHEMA}")
        assert ast.dump(ast.parse(program)) == ast.dump(ast.parse(source))
        if arm == "inline" and v is not None:
            clean = program.splitlines(keepends=True)
            for i, text in enumerate(reasons(c, v), 3):
                suffix = "  | " + text + "\n"
                assert clean[i].endswith(suffix), (c["id"], rev, v, i)
                clean[i] = clean[i].removesuffix(suffix) + "\n"
            program = "".join(clean)
        assert program == source
        commit = w.git("show", "-s", "--format=%ai %ci %s", rev)
        snapshots.append(digest([commit, other, program]))
        versions.append(digest(reasons(c, v)) if v is not None else None)
    return dict(head=w.head, snapshots=snapshots, explanations=versions)


def certify():
    rows = []
    for c, pair in order():
        docs = archive(c)
        prompt, hits, _ = briefing(c, docs)
        out = {}
        for arm in pair:
            with build(c, arm, docs) as w:
                out[arm] = check(w, c, arm)
        assert out["linked"]["snapshots"] == out["inline"]["snapshots"]
        assert out["linked"]["explanations"] == out["inline"]["explanations"]
        assert out["linked"]["head"] != out["inline"]["head"]
        rows.append(
            dict(
                id=c["id"],
                arms=pair,
                prompt=digest([prompt, hits]),
                heads={k: r["head"] for k, r in out.items()},
                snapshots=out["inline"]["snapshots"],
                explanations=out["inline"]["explanations"],
            )
        )
        if len(rows) % 8 == 0:
            print("Verified", len(rows), "pairs")
    lines(SEALS, rows)


def run(folder, cap, retry):
    folder.mkdir(exist_ok=True, parents=True)
    seals = [json.loads(x) for x in SEALS.read_text().splitlines()]
    version = fingerprint()
    for (c, pair), seal in zip(order(), seals, strict=True):
        assert (c["id"], pair) == (seal["id"], seal["arms"])
        root = folder / c["id"]
        pending = [a for a in pair if not completed(root / a)]
        if not pending:
            continue
        docs = archive(c)
        prompt, hits, _ = briefing(c, docs)
        assert digest([prompt, hits]) == seal["prompt"]
        for arm in pending:
            guard(folder, "opus", cap)
            dest = allocate(root / arm, retry)
            with build(c, arm, docs) as w:
                assert w.head == seal["heads"][arm]
                receipt(
                    dest,
                    "opus",
                    cap,
                    w,
                    prompt,
                    dict(id=c["id"], arm=arm, hits=hits, build=version, seal=digest(seal)),
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    p.add_argument("--out", type=Path)
    p.add_argument("--retry", action="store_true")
    p.add_argument("--limit", type=int, default=80, choices=range(1, 91), metavar="PCT")
    a = p.parse_args()
    if a.verify:
        certify()
    else:
        run(a.out.resolve(), a.limit, a.retry)
