"""Vary access to issue comments while keeping one full-client prompt and a fixed author."""

import argparse
import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from random import Random

from field_lab.checkout import inspect_tree
from field_lab.history import digest, git, show
from native_lab.evidence import records
from native_lab.world import command, isolated, trial
from replay_lab.session import fingerprint as worklog_id

from .budget import guard, usage
from .collect import allocate, completed, fingerprint, sha, valid, write
from .effects import DEST, lines_of
from .handoff import copy_store, previous
from .observe import normalized
from .packets import tag
from .portfolio import snapshot
from .score import get, lines
from .subscribe import dispatch
from .ticket_prepare import BRIEF, REQUEST, THREAD, check_tree, exposure
from .ticket_run import configuration, mock_read, ordered, ungutter
from .windows_close import below
from .workspace import CLI

HINT = "The current issue's comments are available at worklog/discussion.txt. "
ASSIGN = BRIEF.replace(HINT, "")
LABELS = ("absent", "preserved", "available", "linked")
PAIR = {"preserved": "absent", "linked": "available"}
CLOSE = datetime(2026, 12, 24, 17, 10, tzinfo=timezone.utc)
TITLE = "Import the current issue"


def roster():
    assert BRIEF.count(HINT) == 1 and "discussion" not in ASSIGN
    jobs = {r["id"]: r for r in ordered()}
    keys = sorted(jobs)
    rng = Random(6241219)
    rng.shuffle(keys)
    for i, k in enumerate(keys, 1):
        arms = list(LABELS)
        rng.shuffle(arms)
        yield jobs[k], dict(id=k, position=i, prompt=tag(ASSIGN), arms=arms)


def prepare_base(original, dest, job):
    # Copy only the sealed ancestor pack. No loose objects, refs, logs, index or settings.
    base = job["base"]
    dest.mkdir()
    git(dest, "init", "-q", "--template=", "--initial-branch=main")
    for k, v in [
        ("core.hooksPath", "/dev/null"),
        ("core.autocrlf", "false"),
        ("gc.auto", "0"),
        ("maintenance.auto", "false"),
    ]:
        git(dest, "config", k, v)
    pack = original / ".git/objects/pack"
    files = list(pack.iterdir())
    assert {f.suffix for f in files} <= {".idx", ".pack", ".rev"}
    assert len({f.stem for f in files}) == 1
    for f in files:
        assert f.is_file() and not f.is_symlink()
        shutil.copyfile(f, dest / ".git/objects/pack" / f.name)
    objects = set(
        git(dest, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
    )
    expected = set(git(original, "rev-list", "--objects", "--no-object-names", base).splitlines())
    assert len(objects) == job["objects"] and objects == expected
    fingerprint = digest(b"\n".join(sorted(objects)))
    assert not (dest / ".git/objects/info/alternates").exists()
    git(dest, "checkout", "-q", "-B", "main", base)
    assert show(dest, "write-tree") == show(original, "rev-parse", base + "^{tree}")
    assert not git(dest, "status", "--porcelain") and not git(dest, "remote")
    inspect_tree(dest)
    git(dest, "remote", "add", "origin", f"https://example.invalid/issue/{job['project']}.git")
    (dest / "worklog").mkdir()
    for f in (original / "worklog").iterdir():
        assert f.is_file() and not f.is_symlink()
        if f.name != "discussion.txt":
            shutil.copyfile(f, dest / "worklog" / f.name)
    return fingerprint


def verify(repo, job, known, blob):
    inspect_tree(repo)
    assert show(repo, "rev-parse", "HEAD^") == job["base"]
    assert show(repo, "show", "-s", "--format=%s", "HEAD") == TITLE
    assert int(show(repo, "log", "-1", "--format=%ct")) == job["opened"] - 1
    names = {REQUEST, THREAD} if known else {REQUEST}
    assert set(show(repo, "diff", "--name-only", "HEAD^", "HEAD").splitlines()) == names
    assert not git(repo, "status", "--porcelain", "--untracked-files=no")
    assert sha(repo / REQUEST) == job["issue"]
    assert (repo / THREAD).exists() == known
    if known:
        assert sha(repo / THREAD) == job["discussion"]
        assert show(repo, "rev-parse", "HEAD:" + THREAD) == blob
    for k in [job["head"], job["landing"]] + ([] if known else [blob]):
        assert (
            git(repo, "cat-file", "--batch-check", data=(k + "\n").encode())
            == (k + " missing\n").encode()
        )
    files = {
        "worklog/" + f.name: f.read_bytes().decode()
        for f in (repo / "worklog").iterdir()
        if "worklog/" + f.name not in (THREAD, REQUEST)
    }
    assert len(files) == job["worklog"] and worklog_id(files) == job["earlier"]
    return show(repo, "rev-parse", "HEAD")


def import_issue(repo, env, job, known):
    stamp = f"@{job['opened'] - 1} +0000"
    clock = dict(env, GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
    command(repo, clock, "git", "add", "-f", "--", REQUEST, *([THREAD] if known else []))
    command(repo, clock, "git", "commit", "-qm", TITLE)


def prepare(parent, job):
    k = job["id"]
    root = parent / "unmarked-ready"
    dest = root / k
    if dest.exists():
        return get(dest / "prepared.json")
    prior = parent / "tickets-ready" / k
    original = prior / "repo"
    assert get(prior / "prepared.json") == job and check_tree(original, job) == job["head"]
    blob = show(original, "rev-parse", "HEAD:" + THREAD)
    note = get(parent / "real/triage" / (k + ".author.json"))["note"]
    assert tag(note) == job["note"]
    doc = dict(
        id=k,
        base=job["base"],
        request=job["issue"],
        earlier=job["earlier"],
        note=job["note"],
        discussion=job["discussion"],
        blob=blob,
        objects=job["objects"],
    )
    with tempfile.TemporaryDirectory(dir=root) as d:
        scratch = Path(d)
        home = scratch / "trial"
        empty = home / "absent"
        empty.mkdir(parents=True)
        doc["ancestry"] = prepare_base(original, empty / "repo", job)
        alternate = home / "available"
        alternate.mkdir()
        shutil.copytree(empty / "repo", alternate / "repo")
        shutil.copyfile(original / THREAD, alternate / "repo" / THREAD)
        for name in ("absent", "available"):
            known = name == "available"
            location = home / name
            repo = location / "repo"
            env = isolated(scratch / ("writer-" + name))
            import_issue(repo, env, job, known)
            head = verify(repo, job, known, blob)
            status = exposure(repo, env, location, note)
            # exposure's second probe is disposable and unique to its enclosing folder.
            if (home / "probe").is_dir():
                (home / "probe").rename(scratch / ("probe-" + name))
            doc[name] = dict(head=head, status=status)
        write(home / "prepared.json", doc)
        home.rename(dest)
    return doc


def distinct(q):
    return [a for a in q["arms"] if a not in PAIR or q[PAIR[a]]["status"] == "linked"]


@contextmanager
def workspace(parent, job, q, arm):
    assert arm in distinct(q)
    name = PAIR.get(arm, arm)
    k = job["id"]
    route = parent / "unmarked-ready" / k
    expected = get(route / "prepared.json")
    assert all(q[x] == v for x, v in expected.items())
    with trial(CLI, None, {"empty.txt": "initializer\n"}, []) as w:
        w.repo.rename(w.root / "empty")
        shutil.copytree(route / name / "repo", w.repo, symlinks=True)
        w.head = verify(w.repo, job, name == "available", q["blob"])
        assert w.head == q[name]["head"]
        if arm in PAIR:
            copy_store(route / name / "replica", Path(w.env["M3M_STORE"]))
        facts = w.facts()["proposed"]
        assert facts["count"] == int(arm in PAIR)
        if arm in PAIR:
            assert tag(facts["entries"][0]["reason"]) == job["note"]
        yield w


def rehearse(info):
    parent, job, position = info
    dest = parent / "unmarked-probes" / (job["id"] + ".json")
    if not dest.exists():
        q = dict(prepare(parent, job), **{x: v for x, v in position.items() if x != "id"})
        received = {}
        for arm in distinct(q):
            with workspace(parent, job, q, arm) as w:
                assert snapshot(w) == dict(changes={}, invalid=[])
                message = mock_read(w, REQUEST)
                if arm in PAIR:
                    claim = w.facts()["proposed"]["entries"][0]["reason"]
                    received[arm] = dict(
                        chars=len(message), full=normalized(claim) in normalized(ungutter(message))
                    )
                else:
                    assert not message
                if PAIR.get(arm, arm) == "available":
                    assert not mock_read(w, THREAD)
        write(dest, dict(**q, probe=received))
    data = get(dest)
    assert all(data[x] == v for x, v in position.items())
    print(
        position["position"],
        position["id"],
        [m["full"] for m in data["probe"].values()],
        flush=True,
    )
    return data


def schedule():
    for (job, position), q in zip(roster(), lines_of("unmarked"), strict=True):
        assert all(q[x] == v for x, v in position.items())
        assert q["base"] == job["base"] and q["note"] == job["note"]
        yield job, q


def inventory(parent):
    gap = False
    for job, q in schedule():
        for arm in distinct(q):
            place = previous(parent / "unmarked" / q["id"] / arm)
            if place:
                assert not gap
                yield job, q, arm, place
            else:
                gap = True


def submit(w, path, q, arm, build):
    # Use the same gate and passive Read meter as M. Freeze the actual prompt hash.
    assert q["prompt"] == tag(ASSIGN) and arm in distinct(q)
    path.mkdir(parents=True)
    req = dict(
        t=datetime.now(timezone.utc).timestamp(),
        treatment=arm,
        model="opus",
        id=q["id"],
        head=w.head,
        build=build,
        prompt=q["prompt"],
        position=q["position"],
    )
    write(path / "request.json", req)
    write(path / "prior.json", records(w.facts()))
    session = dispatch(configuration(w), w.root, w.repo, ASSIGN, path / "trace.jsonl")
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
    print("Returned", q["position"], arm, session["seconds"], usage(session["trace"]), flush=True)
    guard(path.parents[2], "opus", 76, session["trace"])


def conduct(parent, retry):
    from .merge import check_prior
    from .merge import inventory as merged

    check_prior(parent)
    assert len(list(merged(parent))) == 128
    assert all((parent / "ratification/opus" / f"{n:04d}.json").exists() for n in range(1, 769))
    assert 0 < below(parent, "ratification/opus") < 76
    below(parent, "unmarked")
    root = parent / "unmarked"
    root.mkdir(exist_ok=True)
    build = fingerprint()
    print("Verified prefix", len(list(inventory(parent))), flush=True)
    for job, q in schedule():
        if datetime.now(timezone.utc) >= CLOSE:
            print("Stopped at final start time.", flush=True)
            return
        for a in distinct(q):
            where = root / q["id"] / a
            if completed(where):
                continue
            with workspace(parent, job, q, a) as w:
                print("Issue", q["position"], q["id"], a, flush=True)
                submit(w, allocate(where, retry), q, a, build)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["seal", "run"])
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--retry", action="store_true")
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Integrity checks required")
    folder = args.root.resolve()
    if args.phase == "seal":
        for name in ("unmarked-ready", "unmarked-probes"):
            (folder / name).mkdir(exist_ok=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(rehearse, [(folder, j, r) for j, r in roster()]))
        assert len(outcomes) == 114
        lines(DEST / "unmarked.jsonl", outcomes)
    else:
        conduct(folder, args.retry)
