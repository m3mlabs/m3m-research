"""Replay fixed local tool calls on dated parents, without any model session."""

import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

from field_lab.assess import normalize
from field_lab.history import git, pack
from native_lab.bundle import require

from .archive import OUT, code, load
from .read import check_parent, check_start, open_trial, origins
from .setup import diff
from .window import inventory
from .write import common

MISSING = "__handoff_probe_6a51887b_missing__"


def choose(note, case, events):
    """First overlap on any original path, breaking ties by lexical path order."""
    names = {s["path"] for s in note["spans"]}
    for event in events:
        if case in event["prior"] and (shared := names.intersection(event["paths"])):
            return event["commit"], min(shared)
    return None, None


def near(patch, lines):
    """First preimage hunk, contextualized with three lines on each side."""
    match = re.search(rb"^@@ -(\d+)(?:,(\d+))? \+", patch, re.M)
    if match is None or not lines:
        return None
    start = int(match[1])
    count = int(match[2] or 1)
    return max(1, start + int(count == 0) - 3), min(lines, start + count - 1 + 3 + int(count == 0))


def shell(w, args, session, target, expect=0):
    env = dict(
        w.env, M3M_SESSION=session, PATH=str(Path(shutil.which("rg")).parent) + os.pathsep + w.env["PATH"]
    )
    p = subprocess.run(args, cwd=w.repo, env=env, capture_output=True, text=True, timeout=30)
    require(p.returncode == expect and (not expect or not p.stdout), "Tool output changed")
    payload = dict(
        cwd=str(w.repo),
        turn_id="probe",
        session_id=session,
        hook_event_name="PostToolUse",
        tool_name="Bash",
        tool_input=dict(command=shlex.join(args)),
        tool_response=dict(stdout=p.stdout, stderr=p.stderr, interrupted=False),
    )
    raw = subprocess.run(
        [w.cli, "hook", "read", "--harness", "codex"],
        cwd=w.repo,
        env=env,
        capture_output=True,
        text=True,
        input=json.dumps(payload),
        check=True,
        timeout=30,
    ).stdout
    text = json.loads(raw)["hookSpecificOutput"]["additionalContext"] if raw.strip() else ""
    return normalize(target) in normalize(text)


def probe(a, w, commit, path, note, uid):
    name = w.repo / path
    if not name.is_file() or name.is_symlink():
        return dict(problem="No regular file in parent")
    require(name.resolve().is_relative_to(w.repo), "Unexpected path")
    lines = len(name.read_bytes().splitlines())
    repo = a.source / (w.info["project"] + ".git")
    patch = git(repo, "diff", "--no-renames", "-U0", w.head, commit, "--", path)
    span = near(patch, lines)
    if not span:
        return dict(problem="No text hunk in parent")
    target = note["reason"]
    start, end = span
    location = f"{start},{end}p"
    # Unique sessions remove suppression by an earlier return in the same conversation.
    snippet = shell(w, ["sed", "-n", location, path], "window-" + uid, target)
    miss = shell(w, ["rg", "-n", MISSING, path], "search-" + uid, target, expect=1)
    explicit = normalize(target) in normalize(w.m3m("lookup", path))
    return dict(start=start, end=end, window=snippet, search=miss, lookup=explicit)


def jobs(data, rows):
    for r in sorted(rows, key=lambda x: (x["case"], x["arm"])):
        i = r["case"]
        project = r["snapshot"]["project"]
        for note in diff(r["initial"], r["after"]):
            uid = code(r, note)
            commit, path = choose(note, i, data[project])
            yield dict(id=uid, case=i, arm=r["arm"], commit=commit, path=path), note


def check(rows, data, results):
    expected = list(jobs(data, rows))
    for (identity, n), r in zip(expected, results, strict=True):
        require(all(r[k] == v for k, v in identity.items()), "Wrong overlap or selection")
        if identity["commit"] and not r.get("problem"):
            require(all(isinstance(r[k], bool) for k in ("window", "search", "lookup")), "Missing probe")
            require(r["end"] >= r["start"] >= 1, "Invalid read window")
        else:
            require("window" not in r, "Unexpected observation")


def run(a, rows, data):
    mapping = origins(rows)
    results = []
    for identity, note in jobs(data, rows):
        r = identity.copy()
        if r["commit"]:
            i, arm = r["case"], r["arm"]
            repo = a.source / (mapping[i, arm]["snapshot"]["project"] + ".git")
            pack(repo, a.cache, check_parent(repo, r))
            with open_trial(a, mapping, r, arm) as w:
                check_start(w, mapping, r, arm)
                r.update(probe(a, w, r["commit"], r["path"], note, r["id"]))
        results.append(r)
    check(rows, data, results)
    return results


def main():
    p = common()
    p.add_argument("--results", type=Path, default=OUT)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    rows = load(a.results)
    data = inventory(a.source)
    all_records = run(a, rows, data)
    target = a.results / "forward-reach.json"
    if a.verify:
        require(json.loads(target.read_text()) == all_records, "Changed reach")
    else:
        target.write_text(json.dumps(all_records, indent=2) + "\n")
    print("Verified", len(all_records), "notes")


if __name__ == "__main__":
    main()
