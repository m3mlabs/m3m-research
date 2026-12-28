"""Replay one active line per report. A replacement requires an explicit reviewed address."""

import argparse
import tempfile
from functools import partial
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.move_sample import BINARY
from review.renew_plan import validate
from review.upkeep_frame import P, anchors, read, sha

from .neighborhood import cli_call, dated, digest
from .projected_review import Workspace
from .score import lines
from .watch_drift import material, register
from .watch_points import line_text


def place(w, rev, path):
    name = w.repo / path
    assert name.resolve() == name and name.is_relative_to(w.repo)
    state, data = material(w.mirror, rev, path)
    if state == "absent":
        if name.exists():
            assert name.is_file() and not name.is_symlink()
            name.unlink()
    else:
        assert state == "ok" and data is not None
        assert name.is_file() and not name.is_symlink()
        name.write_bytes(data)
        assert data == name.read_bytes()
    w.command("read-tree", rev)
    return line_text(data) if data else []


def alarm(call, rev, key, reason):
    report = call("drift", "--all", "--at", rev)
    rows = [r for g in report["groups"] for r in g["raises"]]
    if not rows:
        return ""
    (m,) = rows
    assert m["id"] == key and m["reason"] == reason and m["tier"] == "confirmed"
    (s,) = m["sides"]
    return s["resolution"]


def maintain(call, w, key, reason, rev, name, plan):
    doc = place(w, rev, name)
    old = call("show", key)
    assert old["tier"] == "confirmed" and old["reason"] == reason and not old["retirement"]
    (side,) = old["sides"]
    op = plan["step"]
    if op == "retire":
        call("retire", key, "--expect", old["token"])
        assert call("show", key)["retirement"] and not alarm(call, rev, key, reason)
        return key, "retire", 1
    line = int(op)
    assert sha(doc[line - 1]) == plan["digest"] and doc.count(doc[line - 1]) == 1
    same = (
        side["resolution"] in ("resolved", "moved")
        and (side["found"] or side["path"]) == name
        and side["start"] == line == side["end"]
    )
    if same:
        new = key
        token = old["token"]
    else:
        answer = call(
            "link",
            name + ":" + op,
            "--keep-reason",
            "--expect",
            old["token"],
            "--replaces",
            key,
            "--at",
            rev,
        )
        if answer is None:
            assert call("show", key)["token"] == old["token"]
            return key, "refused", 0
        assert answer["tier"] == "proposed" and not answer["adjusted"]
        new = answer["id"]
        token = answer["token"]
        assert new != key
        before = call("show", key)
        assert before["retirement"] and before["replaced_by"] == new
    call("confirm", new, "--expect", token)
    mem = call("show", new, "--at", rev)
    assert mem["reason"] == reason and mem["tier"] == "confirmed" and not mem["retirement"]
    assert same or mem["replaces"] == key
    (s,) = mem["sides"]
    assert s["path"] == name and s["start"] == line == s["end"]
    assert not alarm(call, rev, new, reason)
    return (new, "confirm", 1) if same else (new, "replace", 2)


def replay(w, cli, t, d, seq, choices, reason):
    status = dict(steps=[])
    key = register(w, cli, t, reason, status)
    assert key and status == dict(steps=[t["line"]], status="confirmed", adjusted=0)
    call = partial(cli_call, w, cli)
    assert sha(reason) == t["reason"]
    events = []
    pending = False
    for row in seq:
        j = row["index"]
        if not j:
            continue
        v = d["events"][j - 1]
        rev = v["rev"]
        dated(w, rev)
        alert = alarm(call, rev, key, reason)
        record = dict(index=j, rev=rev, prior=pending, alert=alert, result="", writes=0)
        events.append(record)
        pending = bool(alert)
        if not alert:
            continue
        if j not in choices:
            record["result"] = "unplanned"
        elif choices[j]["step"] == "open":
            record["result"] = "open"
        else:
            key, action, n = maintain(call, w, key, reason, rev, t["path"], choices[j])
            record.update(result=action, writes=n)
            pending = not bool(n)
    return dict(n=t["n"], reason=t["reason"], cli=BINARY, history=events, pending=pending)


def run(root, cli):
    assert digest(cli) == BINARY
    folder = root / "questions/channels/dated-renew"
    repos = {n: r for n, r, _ in repositories(RAW)}
    reasons = {t["n"]: s for t, s, terms in anchors()}
    runs = []
    for t, d, seq, choices, control in validate():
        if control["status"] != "confirmed":
            continue
        dest = folder / (str(t["n"]) + ".jsonl")
        if not dest.is_file():
            with tempfile.TemporaryDirectory(prefix="renew-mem-") as temp:
                w = Workspace(Path(temp).resolve(), repos[t["project"]])
                result = replay(w, cli, t, d, seq, choices, reasons[t["n"]])
            lines(dest, [result])
        (result,) = read(dest)
        assert result["reason"] == t["reason"] and result["cli"] == BINARY
        runs.append(result)
        print("Processed", len(runs), "of 33", flush=True)
    lines(P / "dated-renew-operations.jsonl", runs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--cli", type=Path, required=True)
    a = p.parse_args()
    run(a.root, a.cli.resolve())
