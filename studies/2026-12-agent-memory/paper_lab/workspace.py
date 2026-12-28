"""Operator-only checkout construction. No oracle or score in a participant tree."""

import contextlib
import json
import os
from pathlib import Path

from native_lab.world import trial

from .design import ROOT
from .history import SCHEMA, background, digest, reasons, sources

BUILD = (ROOT / ".cache/native-0.1.2").resolve()
CLI = BUILD / "target/debug/m3m"
PLUGIN = BUILD / "plugins/m3m"


def place(root, files):
    for name, data in files.items():
        f = root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(data)
        # Neutralize freshness in the search cache. Event dates live in the data.
        os.utime(f, (1796083200, 1796083200))


def step(w, date, files, message):
    w.env["GIT_AUTHOR_DATE"] = w.env["GIT_COMMITTER_DATE"] = date + "T12:00:00Z"
    place(w.repo, files)
    w.git("add", "--", *files.keys())
    w.git("commit", "-qm", message)


def lookup(w):
    return [r for x in json.loads(w.m3m("lookup", SCHEMA, "--json"))["sites"] for r in x["raises"]]


def write_initial(w, c):
    ids = []
    for j, text in enumerate(reasons(c, 0)):
        ids.append(json.loads(w.m3m("link", f"{SCHEMA}:{4 + j}", "--reason", text, "--json"))["id"])
    return ids


def refresh(w, c, ids):
    state = {r["id"]: r["token"] for r in lookup(w)}
    for uid, text in zip(ids, reasons(c, 1), strict=True):
        w.m3m("update", uid, "--expect", state[uid], "--reason", text, "--json")


@contextlib.contextmanager
def setup(c, arm, docs):
    if arm not in ("archive", "old", "current"):
        raise ValueError(arm)
    files, mid, final = sources(c)
    with trial(CLI, None, files, background(c)) as w:
        w.git("config", "gc.auto", "0")
        w.git("config", "maintenance.auto", "false")
        w.git("switch", "main")
        ids = write_initial(w, c) if arm != "archive" else []
        step(w, "2026-08-18", mid, "feat: hand off account routing and batch delivery")
        step(w, "2026-11-03", final, "docs: record production review and replay policy")
        if arm == "current":
            refresh(w, c, ids)
        w.git("switch", "-qc", "delivery/december")
        expected = [] if not ids else reasons(c, int(arm == "current"))
        rows = lookup(w)
        if sorted(expected) != sorted(r["reason"] for r in rows):
            raise RuntimeError("Unexpected memory coverage")
        # Worklog is in Git as a common snapshot. This makes it available to
        # directory grep, git grep and standard file tools as well as to BM25.
        step(w, "2026-12-01", docs, "chore: refresh local integration archive")
        w.head = w.git("rev-parse", "HEAD").strip()
        yield w


def snapshot(w):
    """Collect submitted Python sources as plain data without following symlinks."""
    result = {}
    for root, dirs, files in os.walk(w.repo, followlinks=False):
        dirs[:] = [d for d in dirs if d not in (".git", ".agents", ".claude", "__pycache__")]
        for name in files:
            if not name.endswith(".py"):
                continue
            p = Path(root) / name
            if p.is_symlink() or not p.is_file() or p.stat().st_size > 500_000:
                raise ValueError("Submission contains a nonregular source")
            result[p.relative_to(w.repo).as_posix()] = p.read_text(errors="replace")
    if len(result) > 256:
        raise ValueError("Unexpected number of Python sources")
    return result


def materials(c, docs, prompt):
    return digest([*sources(c), docs, background(c), prompt])
