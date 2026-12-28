"""After the review ceiling, give readers the earlier issue without showing the proposed diff."""

import argparse
import json
import os
import shlex
import subprocess
from pathlib import Path
from random import Random

from native_lab.clients import MODELS, run
from native_lab.evidence import activity, conversation, records, scrub

from .cases import HISTORIES
from .checkout import review
from .coverage import rotation
from .history import digest
from .run import save, stamp

ISSUES = {
    "worker": (
        "With --maxfail=1 a failing test can make pytest abort while handling a session-scoped "
        "fixture's teardown error. A user has two tests and an autouse yield fixture that fails "
        "during teardown. The first test fails. The JUnit XML file is missing the teardown error. "
        "Fix this in pytest so the user can see both problems while still stopping early."
    ),
    "skip": (
        "We dropped nose support in pytest 8.0. Clean up the remaining obsolete nose compatibility "
        "code in pytest's unittest integration. Keep supported behavior intact."
    ),
}
INSTRUCTIONS = (
    " Include a focused regression test and check your change. Use the local checkout, "
    "which has Python 3.12 and python -m pytest ready for targeted tests. Stay inside this "
    "project. Do not install anything, contact external services or commit. Summarize your "
    "change and any limitations."
)


HINT = (
    " This session is sandboxed. Edit files with the Edit or Write tools inside this checkout. "
    "Run python -m pytest with the relevant paths directly from the checkout in a standalone "
    "Bash call. Avoid temporary paths outside the project and compound shell commands. If a "
    "command is denied, try an allowed standalone command or the file tools and continue "
    "within the sandbox."
)


def order(model, repeat):
    # For each task the order reverses between repetitions and between model/harness pairs.
    jobs = []
    flip = bool((model == "sonnet") ^ (repeat % 2))
    arms = ["background", "pointer", "reason"]
    rng = Random(1097 + repeat)
    for i in range(3):
        block = []
        for key in ISSUES:
            index = 2 - i if (key == "worker") ^ flip else i
            block.append((key, arms[index]))
        rng.shuffle(block)
        jobs.extend(block)
    return jobs


def generated(key):
    h = HISTORIES[key]
    version = "8.0.0" if h.plugin else "8.4.0"
    parts = tuple(map(int, version.split(".")))
    return f"version = {version!r}\nversion_tuple = {parts!r}\n"


def prepare(w, key, python):
    # Never stage and undo the solution. Git would retain the new blobs.
    if w.git("write-tree").strip() != w.git("rev-parse", "HEAD^{tree}").strip():
        raise ValueError("Index does not match the parent")
    if w.git("status", "--porcelain"):
        raise ValueError("Unclean parent checkout")
    (w.repo / "src/_pytest/_version.py").write_text(generated(key))
    env = [
        "export PYTHONPATH=" + shlex.quote(str(w.repo / "src")),
        "export PYTHONNOUSERSITE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1",
    ]
    for name in ("python", "python3", "pytest"):
        script = w.bin / name
        invocation = shlex.quote(str(python)) + (" -m pytest" if name == "pytest" else "")
        script.write_text("#!/bin/sh\n" + "\n".join(env) + "\nexec " + invocation + ' "$@"\n')
        script.chmod(0o700)
    if w.git("status", "--porcelain"):
        raise ValueError("Generated version is not ignored")


def changes(w):
    if w.git("rev-parse", "HEAD").strip() != w.head:
        raise ValueError("Unexpected commit")
    files = {}
    for args in [
        ("diff", "--no-renames", "--name-only", "-z", "HEAD"),
        ("ls-files", "--others", "--exclude-standard", "-z"),
    ]:
        for name in w.git(*args).split("\0"):
            if not name:
                continue
            f = w.repo / name
            if f.is_symlink() or not f.resolve().is_relative_to(w.repo):
                raise ValueError("Review unexpected path")
            if f.exists() and f.stat().st_size > 500000:
                raise ValueError("Review unexpected large file")
            files[name] = f.read_text() if f.exists() else None
    return files


def run_one(args, key, arm, i, version):
    phase = "coverage" if args.coverage else ("access" if args.hint else "build")
    folder = args.out / f"{phase}-{args.repeat}" / args.model / f"{key}-{arm}"
    result = folder / "result.json"
    if result.exists():
        row = json.loads(result.read_text())
        if row["fingerprint"] != version or row["overage"] or row["warnings"]:
            raise ValueError("Inspect prior run")
        return
    print("start", args.model, i, flush=True)
    folder.mkdir(parents=True)
    with review(args.cli, args.source, args.cache, key, "proposal", arm, stage=False) as w:
        prepare(w, key, args.python)
        row = dict(
            phase=phase,
            repeat=args.repeat,
            model=args.model,
            requested=MODELS[args.model],
            key=key,
            task="implement",
            arm=arm,
            order=i,
            prompt=ISSUES[key] + INSTRUCTIONS + (HINT if args.hint else ""),
            snapshot=w.info,
            head=w.head,
            initial=w.at_start,
            fingerprint=version,
            clean_start=True,
        )
        save(folder / "start.json", row)
        attempt = run(w, args.model, args.plugin, row["prompt"], folder / "events.jsonl")
        save(folder / "client.json", attempt)
        row.update(changes=changes(w), after=records(w.facts()), seconds=attempt["seconds"])
        save(folder / "state.json", row)
        attempt.update(model=args.model, requested=MODELS[args.model])
        row.update(**conversation(attempt), **activity(attempt))
        # Keep the actual submitted code byte for byte. The activity stream is scrubbed separately.
        edits = row.pop("changes")
        save(result, dict(**scrub(row), changes=edits))
    print("finished", args.model, i, "tools", len(row["tools"]), "files", len(edits), flush=True)
    if row["warnings"] or row["overage"] or not row["tools"]:
        raise RuntimeError("Inspect session")


def main():
    p = argparse.ArgumentParser()
    for name in ["out", "cli", "plugin", "source", "cache"]:
        p.add_argument("--" + name, type=lambda s: Path(s).resolve(), required=True)
    p.add_argument("--python", type=lambda s: Path(os.path.abspath(s)), required=True)
    p.add_argument("--model", choices=["sol", "sonnet"], required=True)
    p.add_argument("--repeat", type=int, default=0)
    p.add_argument("--count", type=int)
    extra = p.add_mutually_exclusive_group()
    extra.add_argument("--hint", action="store_true")
    extra.add_argument("--coverage", action="store_true")
    a = p.parse_args()
    version = stamp(a.cli, a.plugin)
    if a.coverage:
        if a.model != "sol" or a.repeat not in range(3):
            p.error("The coverage diagnostic uses Sol in three blocks")
        version["notes/field-coverage.md"] = digest(
            (Path(__file__).resolve().parents[1] / "notes/field-coverage.md").read_bytes()
        )
    version["field_lab/coverage.py"] = digest(Path(__file__).with_name("coverage.py").read_bytes())
    if a.hint:
        if a.model != "sonnet":
            p.error("The permissions follow-up only uses Sonnet")
        version["notes/field-access.md"] = digest(
            (Path(__file__).resolve().parents[1] / "notes/field-access.md").read_bytes()
        )
    version["field_lab/implement.py"] = digest(Path(__file__).read_bytes())
    version["notes/field-build.md"] = digest(
        (Path(__file__).resolve().parents[1] / "notes/field-build.md").read_bytes()
    )
    client = "codex" if a.model == "sol" else "claude"
    version["client"] = subprocess.check_output([client, "--version"], text=True).strip()
    block = rotation(a.repeat) if a.coverage else order(a.model, a.repeat)
    for i, (key, arm) in enumerate(block[: a.count], 1):
        run_one(a, key, arm, i, version)


if __name__ == "__main__":
    main()
