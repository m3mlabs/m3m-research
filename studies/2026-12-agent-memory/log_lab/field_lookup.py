"""Reproduce observed selections on the same seeded public worktrees. No agent involved."""

import json
import subprocess

from field_lab.assess import normalize
from forward_lab.freeze import selection
from forward_lab.write import common
from native_lab.bundle import require
from native_lab.evidence import records

from .field import CATALOG, TASKS
from .field_run import lab
from .frame import emit, read
from .trials import BRANCH

# Exact ordered reads in the Sol catalog run. No client-generated shell is executed.
BATCH = [
    (660, 715, "doc/en/example/reportingdemo.rst"),
    (125, 140, "doc/en/how-to/output.rst"),
    (625, 645, "testing/test_runner.py"),
    (455, 475, "testing/test_tmpdir.py"),
    (530, 550, "src/_pytest/assertion/rewrite.py"),
    (355, 368, "src/_pytest/config/__init__.py"),
    (10490, 10545, "doc/en/changelog.rst"),
    (1, 65, CATALOG),
]


def command(steps):
    return "; ".join(f"sed -n '{start},{end}p' {name}" for start, end, name in steps)


def hook(w, steps, note, session):
    text = "".join(
        "".join((w.repo / name).read_text().splitlines(True)[start - 1 : end])
        for start, end, name in steps
    )
    e = dict(
        cwd=str(w.repo),
        session_id=session,
        hook_event_name="PostToolUse",
        tool_name="Bash",
        tool_input=dict(command=command(steps)),
        tool_response=dict(stdout=text, stderr="", interrupted=False),
    )
    p = subprocess.run(
        [w.cli, "hook", "read", "--harness", "codex"],
        env=w.env,
        cwd=w.repo,
        text=True,
        input=json.dumps(e),
        capture_output=True,
        check=True,
    )
    body = json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"] if p.stdout.strip() else ""
    return dict(
        reason=normalize(note["reason"]) in normalize(body),
        id=note["id"] in body,
        limit="no room" in body,
        mentions_file=CATALOG in body,
    )


def check(a, i):
    t = TASKS[i]
    row = read("frame")["rows"][i - 1]
    with lab(a, row, a.out / "linked_seed" / str(i), t["parent"]) as w:
        w.git("switch", "-q", "-c", BRANCH)
        note = next(n for n in records(w.facts()) if n["reason"] == t["reason"])
        current = [selection(s) for s in note["spans"]]
        lookups = current.copy()
        if i == 21:
            lookups += [CATALOG + end for end in [":1", ":50", ":1-65", ""]]
        result = dict(original=t["spans"], current=current, lookup={})
        for loc in lookups:
            p = subprocess.run(
                [w.cli, "lookup", loc], cwd=w.repo, env=w.env, text=True, capture_output=True
            )
            body = p.stdout + p.stderr
            result["lookup"][loc] = dict(
                exit=p.returncode,
                id=note["id"] in body,
                reason=normalize(note["reason"]) in normalize(body),
                blank="blank" in body,
            )
        require(all(result["lookup"][loc]["id"] for loc in current), "Lost note")
        if i == 21:
            result["hooks"] = {
                k: hook(w, v, note, "isolated-" + k)
                for k, v in (("batch", BATCH), ("single", BATCH[-1:]), ("first", BATCH[-1:] + BATCH[:-1]))
            }
        return result


if __name__ == "__main__":
    p = common()
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    data = {i: check(args, i) for i in TASKS}
    emit("field-lookup", data, args.verify)
    print(data)
