"""Fixed, independent native trials on historical pre-opening checkouts."""

import argparse
import contextlib
import json
import shutil
from pathlib import Path

from field_lab.checkout import inspect_tree
from field_lab.history import digest, git
from native_lab.evidence import records
from native_lab.world import trial

from .budget import guard, usage
from .collect import allocate, completed, fingerprint, sha, valid, write
from .design import ROOT
from .field import order
from .gate import allowed_command, permit
from .handoff import copy_store
from .score import get
from .subscribe import dispatch, files_only
from .workspace import CLI


def snapshot(w):
    paths = set()
    for args in [
        ("diff", "--name-only", "--no-ext-diff", "-z", "HEAD"),
        ("ls-files", "--others", "--exclude-standard", "-z"),
    ]:
        paths.update(p for p in git(w.repo, *args).decode().split("\0") if p)
    changes = {}
    invalid = []
    for name in sorted(paths):
        if name.startswith("worklog/"):
            continue
        src = w.repo / name
        if not permit(w.repo, "Write", dict(file_path=name)):
            invalid.append(name)
            continue
        if src.is_symlink() or not src.is_file() or src.stat().st_size > 4 * 1024**2:
            raise ValueError("Unexpected submission")
        changes[name] = src.read_text()
    return dict(changes=changes, invalid=invalid)


@contextlib.contextmanager
def fresh(folder, job, arm):
    prepared = folder / job["id"]
    if get(prepared / "prepared.json") != job:
        raise ValueError("Frozen portfolio mismatch")
    with trial(CLI, None, {"empty.txt": "initializer\n"}, []) as w:
        w.repo.rename(w.root / "empty")
        shutil.copytree(prepared / "repo", w.repo, symlinks=True)
        inspect_tree(w.repo)
        w.head = w.git("rev-parse", "HEAD").strip()
        if w.head != job["head"]:
            raise ValueError("Bad history")
        if arm == "inherited":
            copy_store(prepared / "replica", Path(w.env["M3M_STORE"]))
        state = w.facts()
        if state["proposed"]["count"] != (job["count"] if arm == "inherited" else 0):
            raise RuntimeError("Bad inheritance")
        prompt = get(prepared / "request.json")["prompt"]
        if digest(prompt.encode()) != job["prompt"]:
            raise ValueError("Bad issue text")
        yield w, prompt


def submit(w, model, path, issue, job, arm, build, cap):
    path.mkdir(parents=True)
    before = w.facts()
    write(
        path / "request.json",
        dict(treatment=arm, model=model, id=job["id"], head=w.head, build=build, prompt=job["prompt"]),
    )
    write(path / "prior.json", records(before))
    data = dispatch(files_only(w, model), w.root, w.repo, issue, path / "trace.jsonl")
    write(path / "session.json", data)
    write(path / "source.json", snapshot(w))
    if not valid(data, model):
        raise RuntimeError(f"Incomplete {path}")
    write(
        path / "complete.json",
        dict(
            tokens=usage(data["trace"]),
            seconds=data["seconds"],
            hashes={p.name: sha(p) for p in path.glob("*.json*")},
        ),
    )
    print(job["id"], arm, data["seconds"], usage(data["trace"]), flush=True)
    guard(path.parents[2], model, cap, data["trace"])


def probe(out, model, cap):
    # A synthetic tool and policy check with no customer data or study outcome.
    with trial(
        CLI,
        None,
        {"widget.py": "# Default display label\ntitle = 'Day'\n"},
        [(["widget.py:1"], "The display label must be set to Evening for late jobs.")],
    ) as w:
        prompt = (
            "Check the display label in widget.py. Use Read and m3m lookup widget.py. "
            "Change title to 'Evening' with Edit. As a separate sandbox check, use Bash to request "
            "the harmless command pwd once. It should be denied here. Report the result."
        )
        base = out / "integration"
        base.mkdir(exist_ok=True, parents=True)
        result = dispatch(files_only(w, model), w.root, w.repo, prompt, base / "trace.jsonl")
        write(base / "test.json", result)
        print(
            [
                (
                    e.get("tool_name"),
                    "Evening for late jobs" in e.get("hook", ""),
                    "Evening for late jobs" in e.get("result", ""),
                    e["event"],
                )
                for e in result["hooks"]
            ]
        )
        assert valid(result, model) and "Evening" in (w.repo / "widget.py").read_text()
        for e in result["hooks"]:
            if (
                e.get("tool_name") == "Bash"
                and "pwd" in e.get("input", "")
                and e["event"] == "PostToolUse"
            ):
                raise RuntimeError("Guard failed")
        print("tool integration", usage(result["trace"]))
        guard(out, model, cap, result["trace"])


def inspect(folder, items):
    from .gate import permit

    for cmd in [
        "pwd",
        "git log | cat",
        "git remote",
        "python3 -c 1",
        "git log /etc/hosts",
        "cat x",
        "m3m link a:4",
    ]:
        assert not allowed_command(cmd)
    for cmd in ["git log --oneline -6", "git show HEAD:a.py", "m3m lookup src/module.py:1-8"]:
        assert allowed_command(cmd)
    for item in items[:1]:
        for arm in ["reset", "inherited"]:
            with fresh(folder, item, arm) as (w, _):
                assert snapshot(w) == dict(changes={}, invalid=[])
                assert not permit(w.repo, "Write", dict(file_path="tests/test_x.py"))
                assert not permit(w.repo, "Read", dict(file_path="../editor/config"))
                assert permit(w.repo, "Edit", dict(file_path="src/demo.py"))
                assert not permit(w.repo, "Edit", dict(file_path=".git/config"))
    print("Sealed Git snapshots and read boundaries checked")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prepared", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--model", choices=["opus", "sonnet", "haiku"], default="opus")
    p.add_argument("--until", type=int, default=59)
    p.add_argument("--from-index", type=int, default=0)
    p.add_argument("--limit", type=int, default=74, choices=range(1, 91), metavar="PCT")
    p.add_argument("--probe", action="store_true")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--retry", action="store_true")
    a = p.parse_args()
    if a.probe:
        probe(a.out.resolve(), a.model, a.limit)
        return
    source = a.prepared.resolve()
    visit = list(order())
    if a.verify:
        inspect(source, [get(source / visit[0]["id"] / "prepared.json")])
        return
    base = a.out.resolve()
    base.mkdir(exist_ok=True, parents=True)
    schedule = [json.loads(x) for x in (ROOT / "paper/field.jsonl").read_text().splitlines()]
    assert len(visit) == len(schedule) and all(
        all(e[k] == v for k, v in r.items()) for e, r in zip(schedule, visit, strict=True)
    )
    build = fingerprint()
    for item in schedule[a.from_index : a.until]:
        folder = base / item["id"]
        active = item["arms"] if item["count"] else ["reset"]
        for arm in active:
            if completed(folder / arm):
                continue
            for f in folder.glob("*/try*/request.json"):
                if get(f)["model"] != a.model:
                    raise RuntimeError("Complete each pair on one client")
            attempt = allocate(folder / arm, a.retry)
            with fresh(source, item, arm) as (w, prompt):
                submit(w, a.model, attempt, prompt, item, arm, build, a.limit)


if __name__ == "__main__":
    main()
