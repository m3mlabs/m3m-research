"""M participants. Never run the project in a session with access to a subscription."""

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from native_lab.evidence import hook_event, records
from native_lab.world import trial

from .budget import guard as cap
from .budget import usage
from .collect import allocate, completed, fingerprint, sha, valid, write
from .effects import DEST, lines_of
from .gate import permit
from .handoff import copy_store, previous
from .observe import normalized
from .packets import tag
from .portfolio import snapshot
from .score import get, lines
from .subscribe import dispatch, files_only
from .ticket_meter import capture
from .ticket_prepare import BRIEF, REQUEST, SEPARATOR, THREAD, check_tree, commit, schedule
from .windows_close import PANELS, below, delivered
from .workspace import CLI

CLOSE = datetime(2026, 12, 24, 5, 0, tzinfo=timezone.utc)


def separate(job):
    return [a for a in job["arms"] if a != "summary" or job["status"] == "linked"]


def ordered():
    current = lines_of("tickets")
    assert [(job["id"], job["arms"]) for job in current] == list(schedule())
    for row in current:
        assert row["prompt"] == tag(BRIEF)
        assert row["status"] in {"linked", "abstention", "rejected"}
        assert bool(row["chars"]) == (row["status"] != "abstention")
    return current


@contextmanager
def fresh(root, job, arm):
    assert arm in separate(job)
    dest = root / "tickets-ready" / job["id"]
    assert get(dest / "prepared.json") == job
    with trial(CLI, None, {"empty.txt": "initializer\n"}, []) as w:
        w.repo.rename(w.root / "empty")
        shutil.copytree(dest / "repo", w.repo, symlinks=True)
        if arm == "source":
            assert check_tree(w.repo, job) == job["head"]
            commit(w.repo, w.env, job["opened"], expand=True)
        w.head = check_tree(w.repo, job, arm == "source")
        if arm == "summary":
            copy_store(dest / "replica", Path(w.env["M3M_STORE"]))
        facts = w.facts()["proposed"]
        assert facts["count"] == int(arm == "summary")
        if arm == "summary":
            assert tag(facts["entries"][0]["reason"]) == job["note"]
        yield w


def mock_read(w, file):
    src = w.repo / file
    body = src.read_bytes().decode()
    length = len(body.split("\n"))
    msg = dict(
        hook_event_name="PostToolUse",
        session_id="check",
        tool_name="Read",
        cwd=str(w.repo),
        tool_input=dict(file_path=str(src)),
        tool_response=dict(
            type="text",
            file=dict(
                filePath=str(src), content=body, numLines=length, startLine=1, totalLines=length
            ),
        ),
    )
    assert capture(w.repo, msg)["digest"] == tag(body.replace("\r\n", "\n"))
    hook = subprocess.run(
        [w.cli, "hook", "read", "--harness", "claude-code"],
        input=json.dumps(msg),
        capture_output=True,
        cwd=w.repo,
        check=True,
        text=True,
        env=w.env,
        timeout=55,
    )
    return hook_event(dict(tool_name="Read", hook=hook.stdout))["hook"]


def ungutter(msg):
    return "\n".join(line[4:] if line.startswith("  | ") else line for line in msg.splitlines())


def configuration(w):
    args, env = files_only(w, "opus")
    entry = args.index("--settings") + 1
    settings = json.loads(args[entry])
    meter = Path(__file__).resolve().with_name("ticket_meter.py")
    cmd = shlex.join([sys.executable, "-BS", str(meter), str(w.repo)])
    settings["hooks"]["PostToolUse"].append(
        {"matcher": "Read", "hooks": [{"type": "command", "command": cmd}]}
    )
    args[entry] = json.dumps(settings)
    return args, env


def submit(w, path, job, arm, build):
    path.mkdir(parents=True)
    write(
        path / "request.json",
        dict(
            t=datetime.now(timezone.utc).timestamp(),
            treatment=arm,
            model="opus",
            id=job["id"],
            head=w.head,
            build=build,
            prompt=job["prompt"],
        ),
    )
    write(path / "prior.json", records(w.facts()))
    session = dispatch(configuration(w), w.root, w.repo, BRIEF, path / "trace.jsonl")
    log = w.root / "ticket-reads.jsonl"
    reads = [json.loads(x) for x in log.read_text().splitlines()] if log.is_file() else []
    write(path / "reads.json", dict(reads=reads))
    write(path / "session.json", session)
    write(path / "source.json", snapshot(w))
    if not valid(session, "opus"):
        raise RuntimeError(f"Incomplete {path}")
    assert w.git("rev-parse", "HEAD").strip() == w.head
    assert not w.git("diff", "--name-only", "HEAD", "--", "worklog")
    write(
        path / "complete.json",
        dict(
            tokens=usage(session["trace"]),
            seconds=session["seconds"],
            hashes={p.name: sha(p) for p in path.glob("*.json*")},
        ),
    )
    print(job["id"], arm, session["seconds"], usage(session["trace"]), flush=True)
    cap(path.parents[2], "opus", 76, session["trace"])


def verify(parent, job):
    receipt = dict(id=job["id"], head=job["head"], status=job["status"])
    for arm in separate(job):
        with fresh(parent, job, arm) as w:
            assert snapshot(w) == {"changes": {}, "invalid": []}
            for file in (REQUEST, THREAD):
                assert permit(w.repo, "Read", dict(file_path=file))
                assert not permit(w.repo, "Write", dict(file_path=file))
            msg = mock_read(w, REQUEST)
            assert not mock_read(w, THREAD)
            receipt[arm] = w.head
            receipt[arm + "_bytes"] = (w.repo / REQUEST).stat().st_size
            if arm == "summary":
                note = w.facts()["proposed"]["entries"][0]["reason"]
                receipt.update(
                    returned=bool(msg),
                    chars=len(msg),
                    full=normalized(note) in normalized(ungutter(msg)),
                )
            else:
                assert not msg
    assert receipt["head"] == receipt["archive"] != receipt["source"]
    assert receipt["head"] == receipt.get("summary", receipt["head"])
    receipt["discussion_bytes"] = (
        receipt["source_bytes"] - receipt["archive_bytes"] - len(SEPARATOR.encode())
    )
    assert receipt["discussion_bytes"] > 0
    return receipt


def practice(parent):
    folder = parent / "ticket-probes"
    folder.mkdir(exist_ok=True)
    output = []
    for i, job in enumerate(ordered(), 1):
        path = folder / (job["id"] + ".json")
        if not path.exists():
            write(path, verify(parent, job))
        r = get(path)
        assert (r["id"], r["head"]) == (job["id"], job["head"])
        output.append(r)
        print(i, r["id"], r.get("full"), flush=True)
    lines(DEST / "ticket-hooks.jsonl", output)


def guard(parent):
    # No additional calls unless both previous schedules were actually delivered.
    for panel in PANELS:
        assert (DEST / (panel + "-first-window.json")).exists()
        assert len(delivered(parent, panel)) == 2 * len(lines_of(panel))
    assert all(
        previous(parent / "ownership" / job["id"] / arm)
        for job in get(DEST / "ownership.json")
        for arm in job["arms"]
    )
    for name in [*PANELS, "ownership", "tickets"]:
        below(parent, name)


def collect(parent, retry):
    guard(parent)
    dest = parent / "tickets"
    dest.mkdir(exist_ok=True)
    build = fingerprint()
    for i, (job, expected) in enumerate(zip(ordered(), lines_of("ticket-hooks"), strict=True), 1):
        assert expected["id"] == job["id"]
        where = dest / job["id"]
        if datetime.now(timezone.utc) >= CLOSE:
            print("Reached the protocol's final time limit.")
            return
        for arm in separate(job):
            if completed(where / arm):
                continue
            path = allocate(where / arm, retry)
            with fresh(parent, job, arm) as w:
                assert w.head == expected[arm]
                print("Ticket", i, arm, flush=True)
                submit(w, path, job, arm, build)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["verify", "run"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--retry", action="store_true")
    a = p.parse_args()
    if not __debug__:
        raise SystemExit("Run with integrity checks enabled")
    root = a.root.resolve()
    if a.phase == "verify":
        practice(root)
    else:
        collect(root, a.retry)
