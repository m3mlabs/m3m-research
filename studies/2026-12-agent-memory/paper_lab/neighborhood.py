"""Two policy histories. Only explicit Git inputs enter the isolated m3m workspaces."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.citation_frame import sha
from review.citation_store import TEXT
from review.move_sample import BINARY
from review.neighbor_plan import ARMS, jobs, validate
from review.slate_design import signature
from review.verify import PAPER, records

from .citation_review import WAIT
from .collect import sha as digest
from .collect import write
from .neighbor_inputs import folder, identity
from .projected import admissible, admit
from .projected_review import Workspace, blobid
from .score import get, lines


def cli_call(w, cli, *args):
    assert all(
        Path(w.home[k]).is_relative_to(w.repo.parent)
        for k in ("HOME", "M3M_STORE", "XDG_DATA_HOME")
    )
    cmd = [cli, *args, "--json"]
    p = subprocess.run(cmd, cwd=w.repo, env=w.home, capture_output=True, timeout=WAIT)
    if p.returncode:
        error = p.stderr.decode(errors="replace")
        if args[0] == "link" and error.startswith(
            ("Error: selection ", "Error: the selections quote ")
        ):
            return None
        raise RuntimeError((args[0], p.returncode, error[:300]))
    return json.loads(p.stdout)


def point(w, revision):
    w.command("update-ref", "refs/heads/main", revision)
    assert w.command("rev-parse", "HEAD").decode().strip() == revision


def dated(w, revision):
    """--at supplies blob contents. Continuity draws candidate names from the index."""
    point(w, revision)
    w.command("read-tree", "--empty")
    w.command("read-tree", revision)
    tree = w.command("write-tree").decode().strip()
    assert tree == w.command("rev-parse", revision + "^{tree}").decode().strip()
    return tree


def save(w, cli, project, row, names, known):
    task = row["task"]
    rev = task["rev"]
    slot = sha("release|" + project + "|" + rev)[:16]
    message = TEXT.format(slot=slot, short=rev[:11])
    log = dict(reason=sha(message), steps=[])
    if not row["spans"]:
        return log
    targets = {p for p, _, _ in row["spans"]}
    subset = {names[r["p"]]: r for r in row["source"] if r["p"] in targets}
    if not admit(subset):
        return dict(log, blocked=True)
    assert len(subset) == len(targets)
    point(w, rev)
    # Confirm checks the worktree, even when linking with --at. Materialize
    # only the marked regular blobs and verify both their bytes and Git IDs.
    w.place({name: c["oid"] for name, c in subset.items()})
    w.command("read-tree", rev)
    for name, c in subset.items():
        path = w.repo / name
        assert path.resolve() == path and path.is_relative_to(w.repo)
        raw = path.read_bytes()
        assert sha(raw.decode()) == c["text"] and c["oid"] == blobid(raw)
    for alias in ("spans", "fallback"):
        selections = [f"{names[p]}:{a}-{b}" for p, a, b in row[alias]]
        if not selections:
            break
        t = cli_call(w, cli, "link", *selections, "--reason", message, "--at", rev)
        if t is None:
            log["steps"].append("refused")
            continue
        assert t["tier"] == "proposed"
        checked = cli_call(w, cli, "show", t["id"], "--at", rev)
        assert checked["reason"] == message and checked["tier"] == "proposed"
        assert checked["id"] == t["id"] and checked["token"] == t["token"]
        done = cli_call(w, cli, "confirm", t["id"], "--expect", t["token"])
        assert done["tier"] == "confirmed" and done["id"] == t["id"]
        assert message not in known
        known[message] = (task["i"], t["id"], len(selections))
        log["steps"].append("confirmed")
        log.update(accepted=alias, adjusted=len(t["adjusted"]))
        return log
    return log


def retrieve(w, cli, name, item, rev, known):
    assert item["why"] == "ok" and admissible(name)
    reply = cli_call(w, cli, "lookup", name, "--at", rev)
    assert reply["path"] == name and reply["schema_version"] == 6

    def code(r):
        k, handle, count = known[r["reason"]]
        assert handle == r["id"] and r["tier"] == "confirmed"
        assert len(r["sides"]) == count
        return [
            k,
            sum(int(bool(t["drifted"])) for t in r["sides"]),
            sum(t["resolution"] != "resolved" for t in r["sides"]),
        ]

    results = [[code(e) for e in site["raises"]] for site in reply["sites"]]
    extra = [code(e) for e in reply["elsewhere"]]
    keys = [k for group in [*results, extra] for k, _, _ in group]
    assert len(keys) == len(set(keys))
    return dict(p=item["p"], sites=results, elsewhere=extra)


def replay(job, record, mirror, cli, arm):
    project = record["plan"]["project"]
    names = {int(p): name for p, name in record["names"].items()}
    for p, name in names.items():
        assert admissible(name) and identity(name) == job[1]["paths"][p]
    known = {}
    calls = []
    with tempfile.TemporaryDirectory(prefix="research-neighbors-") as temporary:
        w = Workspace(Path(temporary).resolve(), mirror)
        events = record["plan"]["rows"]
        for n, row in enumerate(events, 1):
            task = row["task"]
            read = "parent" in task
            post = "save" in task and (arm == "enriched" or task["save"] == "forward")
            if not read and not post:
                continue
            ev = dict(i=task["i"], prior=len(known), inputs=signature(row))
            if read:
                rev = task["parent"]
                ev["tree"] = dated(w, rev)
                for k in ("query", "extra"):
                    ev[k] = [
                        retrieve(w, cli, names[x["p"]], x, rev, known)
                        for x in row[k]
                        if x["why"] == "ok"
                    ]
            if post:
                ev["registration"] = save(w, cli, project, row, names, known)
            calls.append(ev)
            if n % 100 == 0:
                print("Events", n, "of", len(events), "in", project, arm, flush=True)
    return dict(project=project, mode=arm, cli=BINARY, events=calls)


def main(root, cli):
    assert digest(cli) == BINARY
    saved = iter(records("neighbor-plan"))
    repos = {p: r.resolve() for p, r, t in repositories(RAW)}
    history = []
    for n, job in enumerate(jobs(), 1):
        name = job[0]["project"]
        dest = folder(root, name)
        record = get(dest / "inputs.json")
        assert record["plan"] == next(saved)
        validate(record["plan"], job)
        for arm in ARMS:
            path = dest / (arm + "-dated.json")
            if not path.exists():
                write(path, replay(job, record, repos[name], cli, arm))
            result = get(path)
            assert result["project"] == name and result["mode"] == arm and result["cli"] == BINARY
            history.append(result)
            print("Completed", len(history), "of 90 histories", flush=True)
    assert not list(saved) and len(history) == 90
    lines(PAPER / "neighbor-replay.jsonl", history)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cli", type=Path, required=True)
    a = p.parse_args()
    main(a.root.resolve(), a.cli.resolve())
