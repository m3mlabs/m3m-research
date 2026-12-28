"""Run independent, single-prompt native sessions. Save only observable actions and outcomes."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from .clients import MODELS, run
from .tasks import schedule, snapshot
from .world import trial


def inputs():
    root = Path(__file__).parent
    files = [
        root / name
        for name in (
            "clients.py",
            "world.py",
            "tap.py",
            "run.py",
            "hidden.py",
            "tasks.py",
            "score_notes.txt",
        )
    ]
    files += list((root / "fixture").rglob("*"))
    files = [f for f in files if f.is_file() and f.suffix in (".py", ".md", ".txt")]
    return {
        f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(files)
    }


def tag(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:12]


def save(path, obj):
    tmp = path.with_suffix(".partial")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def observe_world(w, files):
    changed = {}
    for f in w.repo.rglob("*"):
        rel = f.relative_to(w.repo).as_posix()
        if rel.startswith(".") or "__pycache__" in rel or f.is_symlink() or not f.is_file():
            continue
        if f.suffix not in (".py", ".md", ".txt") or f.stat().st_size > 60000:
            continue
        body = f.read_text()
        if files.get(rel) != body:
            changed[rel] = body
    for name in files:
        if not (w.repo / name).is_file():
            changed[name] = None
    # A fresh copy receives file edits without copying any credentials or session state.
    for rel, value in changed.items():
        dest = w.observer / rel
        if value is None:
            dest.unlink(missing_ok=True)
        else:
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_text(value)
    return changed


def next_read(w, case):
    name = {
        "printer": "printfeed",
        "label": "labels",
        "vendor": "bundles",
        "routine": "console",
        "capture": "receiving",
    }[case.split("_")[0]]
    path = "dock/" + name + ".py"
    dest = w.observer / path
    if not dest.is_file():
        return ""
    event = dict(
        cwd=str(w.observer),
        session_id="new-reader",
        hook_event_name="PostToolUse",
        tool_name="Bash",
        tool_input={"command": f"cat {path}"},
        tool_response={"stdout": dest.read_text(), "stderr": "", "interrupted": False},
    )
    p = subprocess.run(
        [w.cli, "hook", "read", "--harness", "codex"],
        cwd=w.observer,
        env=w.other,
        text=True,
        input=json.dumps(event),
        capture_output=True,
        check=True,
    )
    if not p.stdout.strip():
        return ""
    return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"]


def session(model, case, root, cli, plugin):
    folder = root / model / case
    folder.mkdir(parents=True)
    files, links, prompt = snapshot(case)
    print("start", model, case, flush=True)
    with trial(cli, None, files, links) as w:
        before = w.facts()
        if before["proposed"]["count"] != len(links):
            raise RuntimeError("Seed records differ")
        row = dict(
            model=model,
            branch=w.git("branch", "--show-current").strip(),
            requested=MODELS[model],
            case=case,
            head=w.head,
            prompt=prompt,
            fingerprint=tag(inputs()),
            before=before,
        )
        save(folder / "start.json", row)
        result = run(w, model, plugin, prompt, folder / "trace.jsonl")
        row.update(result)
        save(folder / "response.json", row)
        row["changed"] = observe_world(w, files)
        row["next_read"] = next_read(w, case)
        row["after"] = w.facts(observer=True)
        row["diff"] = w.git("diff", "HEAD", "--", "dock", "records", "test_dock.py", "README.md")
        save(folder / "run.json", row)
    trace = row["trace"]
    done = [r for r in trace if r["kind"] in ("turn.completed", "result")]
    observed = {h["model"] for h in row["hooks"] if h.get("model")}
    observed.update(r["model"] for r in trace if r.get("model") and r["model"] != "<synthetic>")
    overage = any((r.get("rate_limit_info") or {}).get("isUsingOverage") for r in trace)
    success = bool(done and not done[0].get("is_error") and row["rc"] == 0)
    print(
        "end",
        model,
        case,
        row["seconds"],
        "complete",
        success,
        "model",
        sorted(observed),
        "actions",
        sum(h["event"] == "PostToolUse" for h in row["hooks"]),
        "changed",
        list(row["changed"]),
        "proposed",
        row["after"]["proposed"]["count"],
        flush=True,
    )
    if not success or observed != {MODELS[model]} or overage:
        raise RuntimeError(f"Inspect the provider result before continuing {model} {case}")


def main():
    p = argparse.ArgumentParser()
    for name in ("root", "cli", "plugin"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--model", required=True, choices=MODELS)
    p.add_argument(
        "--count", type=int, default=8, choices=range(1, 9), help="Total assignments in schedule order"
    )
    a = p.parse_args()
    a.root.mkdir(parents=True, exist_ok=True)
    for case in dict(schedule(MODELS))[a.model][: a.count]:
        row = a.root / a.model / case / "run.json"
        if row.exists():
            saved = json.loads(row.read_text())
            if saved["fingerprint"] != tag(inputs()):
                raise RuntimeError("Study changed since saved trial")
            if saved["rc"] or any(
                (r.get("rate_limit_info") or {}).get("isUsingOverage") for r in saved["trace"]
            ):
                raise RuntimeError("A previous attempt needs provider review")
            continue
        session(a.model, case, a.root, a.cli.resolve(), a.plugin.resolve())


if __name__ == "__main__":
    main()
