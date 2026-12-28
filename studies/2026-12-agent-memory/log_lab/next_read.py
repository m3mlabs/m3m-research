"""Explore exposure on the six correct Click patches with or without their memory edits."""

import json
import subprocess

from field_lab.archive import PRIVATE
from field_lab.assess import normalize
from forward_lab.mechanism import PATH
from forward_lab.reader_archive import materialize
from forward_lab.setup import store_digest, workspace
from forward_lab.write import common
from native_lab.bundle import require
from native_lab.evidence import records

from .archive import CASE
from .frame import emit, read
from .landing import apply
from .packets import participants
from .trials import BRANCH

SPAN = PATH + ":560-600"


def hook(w, harness, verb, event):
    response = subprocess.run(
        [w.cli, "hook", verb, "--harness", harness],
        cwd=w.repo,
        env=w.env,
        check=True,
        capture_output=True,
        text=True,
        input=json.dumps(event),
    )
    if not response.stdout.strip():
        return ""
    require(not PRIVATE.search(response.stdout), "Unexpected data from hook")
    if not response.stdout.strip().startswith("{"):
        return response.stdout.strip()
    return json.loads(response.stdout)["hookSpecificOutput"]["additionalContext"]


def reader(w, harness, label):
    session = dict(cwd=str(w.repo), session_id=f"followup-{label}-{harness}")
    start = dict(**session, hook_event_name="SessionStart", source="startup")
    text = "".join((w.repo / PATH).read_text().splitlines(keepends=True)[559:600])
    event = dict(
        **session,
        hook_event_name="PostToolUse",
        tool_name="Bash",
        tool_input=dict(command=f"sed -n '560,600p' {PATH}"),
        tool_response=dict(stdout=text, stderr="", interrupted=False),
    )
    return hook(w, harness, "session-start", start), hook(w, harness, "read", event)


def inspect(w, prior, background, label):
    startup, bodies = {}, {}
    for h in ("codex", "claude-code"):
        startup[h], bodies[h] = reader(w, h, label)
    bodies["lookup"] = w.m3m("lookup", SPAN)
    relevant = [m for m in records(w.facts()) if m["id"] not in background]
    require(len(relevant) == 1, "Unexpected visible note count")
    (note,) = relevant
    return dict(
        startup=startup,
        note=note["id"],
        inherited=note["reason"] == prior["reason"],
        drifted=sum(s["drifted"] for s in note["spans"]),
        spans=len(note["spans"]),
        responses={
            k: dict(
                full=normalize(note["reason"]) in normalize(v),
                inherited=normalize(prior["reason"]) in normalize(v),
                body=v.strip(),
            )
            for k, v in bodies.items()
        },
    )


def replay(a, r, background, *, keep):
    folder = a.out / r["model"] / f"{r['order']:02d}" / "saved" if keep else a.out / "seeds/reason"
    require(store_digest(folder) == r["saved" if keep else "prior"], "Changed starting state")
    (prior,) = [n for n in r["initial"] if n["id"] not in background]
    patch = materialize(a.source, r)
    with workspace(a, CASE, r["snapshot"]["head"], folder) as w:
        apply(w, patch)
        w.git("add", "--", *patch)
        w.git("commit", "--quiet", "-m", "test: apply submitted completion patch")
        tree = w.git("write-tree").strip()
        w.git("switch", "-q", "main")
        w.git("merge", "--quiet", "--ff-only", BRANCH)
        require(tree == w.git("write-tree").strip(), "Incorrect merged project")
        merged = inspect(w, prior, background, "merged")
        w.m3m("land", BRANCH)
        w.git("switch", "-q", "-c", "work/next")
        future = inspect(w, prior, background, "next")
        require(tree == w.git("write-tree").strip(), "Changed tree")
    return dict(tree=tree, merged=merged, next_branch=future)


def trials(a):
    rows = participants("discovery")
    background = {m["id"] for m in next(r for r in rows if r["arm"] == "logs")["initial"]}
    grades = read("discovery-checks")
    result = {}
    for r in rows:
        if r["arm"] != "reason":
            continue
        check = grades[r["id"]]["control"]["submitted"]
        require(check["nested"] and check["chained"], "Unsafe to call this warning obsolete")
        submitted = replay(a, r, background, keep=True)
        omitted = replay(a, r, background, keep=False)
        require(submitted["tree"] == omitted["tree"], "Code differs")
        result[r["id"]] = dict(submitted=submitted, omitted=omitted)
        print(r["id"], r["model"], submitted["next_branch"]["drifted"], flush=True)
    require(len(result) == 6, "Incomplete comparison")
    require(not PRIVATE.search(json.dumps(result)), "Unexpected private information")
    return result


if __name__ == "__main__":
    p = common()
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    emit("next-read", trials(args), args.verify)
