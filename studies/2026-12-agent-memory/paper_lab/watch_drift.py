"""One fixed advice record in an isolated m3m history per original report."""

import argparse
import json
import re
import tempfile
from pathlib import Path

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from replay_lab.validate import normalized
from review.move_sample import BINARY
from review.upkeep_calendar import validate
from review.upkeep_frame import P, sha

from .neighborhood import cli_call, dated, digest, point
from .projected import BLOCK, MAX_BLOB
from .projected_review import Workspace, bytes_for
from .score import lines
from .watch_points import line_text


def material(repo, rev, name):
    assert re.fullmatch("[0-9a-f]{40}", rev)
    if (
        not re.fullmatch(r"[a-zA-Z0-9/._+-]+", name)
        or name.startswith(("-", "/"))
        or any(normalized(p) in BLOCK | {".env"} for p in name.split("/"))
    ):
        return "name", None
    record = git(repo, "ls-tree", "-lz", rev, "--", ":(literal)" + name)
    if not record:
        return "absent", None
    meta, p = record[:-1].split(b"\t")
    assert p == name.encode() and record[-1:] == b"\0"
    mode, kind, oid, size = meta.decode().split()
    if mode not in ("100644", "100755") or kind != "blob":
        return "mode", None
    if int(size) > MAX_BLOB:
        return "size", None
    raw = dict(bytes_for(repo, [oid]))[oid]
    assert len(raw) == int(size)
    try:
        raw.decode()
    except UnicodeDecodeError:
        return "encoding", None
    return ("binary", None) if b"\0" in raw else ("ok", raw)


def register(w, cli, t, message, result):
    rev = t["landing"]
    name = t["path"]
    if not t["line"]:
        result["status"] = "no_site"
        return
    status, data = material(w.mirror, rev, name)
    if status != "ok":
        result["status"] = status
        return
    assert sha(line_text(data)[t["line"] - 1]) == t["digest"]
    point(w, rev)
    p = w.repo / name
    assert p.resolve() == p and p.is_relative_to(w.repo)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("xb") as f:
        f.write(data)
    w.command("read-tree", rev)
    assert not p.is_symlink() and p.read_bytes() == data
    for start in dict.fromkeys((t["line"], t["extend"])):
        chosen = f"{name}:{start}-{t['line']}"
        item = cli_call(w, cli, "link", chosen, "--reason", message, "--at", rev)
        result["steps"].append(start)
        if item is None:
            continue
        assert item["tier"] == "proposed"
        key = item["id"]
        checked = cli_call(w, cli, "show", key, "--at", rev)
        assert checked["reason"] == message and checked["tier"] == "proposed"
        assert checked["id"] == key and checked["token"] == item["token"]
        confirmed = cli_call(w, cli, "confirm", key, "--expect", item["token"])
        assert confirmed["id"] == key and confirmed["tier"] == "confirmed"
        result.update(status="confirmed", adjusted=len(item["adjusted"]))
        return key
    result["status"] = "refused"


def replay(root, repo, cli, t, message, d):
    result = dict(n=t["n"], reason=sha(message), cli=BINARY, steps=[], checks=[])
    assert t["reason"] == result["reason"]
    w = Workspace(root, repo)
    key = register(w, cli, t, message, result)
    if not key:
        return result

    def verify(row):
        assert row["reason"] == message and row["id"] == key and row["tier"] == "confirmed"
        (side,) = row["sides"]
        return side

    def fetch(rev):
        dated(w, rev)
        answer = cli_call(w, cli, "drift", "--all", "--at", rev)
        assert answer["schema_version"] == 6 and answer["rule"] == "lines-bytes-v1"
        sides = [verify(r) for g in answer["groups"] for r in g["raises"]]
        assert len(sides) <= 1
        data = dict(rev=rev, raised=bool(sides))
        if sides:
            s = sides[0]
            # The CLI can omit the optional evidence block. Its absence
            # changes neither the presence of the raise nor the resolution.
            evidence = s.get("evidence")
            if evidence is not None:
                assert evidence["snapshot"] == "commit"
            data.update(
                state=s["resolution"],
                path=sha(s["path"]),
                signals=[x["code"] for x in evidence["items"]] if evidence else [],
            )
        return data

    inputs = [t["landing"]]
    for v in d["events"]:
        inputs.extend((v["prev"], v["rev"]))
    inputs.append(t["tip"])
    for n, rev in enumerate(dict.fromkeys(inputs), 1):
        result["checks"].append(fetch(rev))
        if n % 100 == 0:
            print("Checked", n, "in", t["n"], flush=True)
    assert not result["checks"][0]["raised"]
    dated(w, t["tip"])
    status, data = material(repo, t["tip"], t["path"])
    result["file"] = status
    if status == "ok":
        assert data is not None
        lookup = cli_call(w, cli, "lookup", t["path"], "--at", t["tip"])
        assert lookup["path"] == t["path"] and lookup["schema_version"] == 6
        hits = [verify(m) for f in lookup["sites"] for m in f["raises"]]
        more = [verify(m) for m in lookup["elsewhere"]]
        assert len(hits) + len(more) <= 1
        result.update(lookup=bool(hits), elsewhere=bool(more))
    return result


def run(root, cli):
    assert digest(cli) == BINARY
    repos = {name: repo for name, repo, _ in repositories(RAW)}
    dest = root / "questions/channels/dated-drift"
    log = []
    for t, text, terms, d in validate():
        path = dest / (str(t["n"]) + ".jsonl")
        if not path.exists():
            with tempfile.TemporaryDirectory(prefix="decision-drift-") as folder:
                res = replay(Path(folder).resolve(), repos[t["project"]], cli, t, text, d)
            lines(path, [res])
        saved = json.loads(path.read_text())
        assert saved["n"] == t["n"] and saved["cli"] == BINARY and saved["reason"] == t["reason"]
        log.append(saved)
        print("Finished", len(log), "of 37", flush=True)
    lines(P / "dated-upkeep-drift.jsonl", log)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--cli", type=Path, required=True)
    a = p.parse_args()
    run(a.root, a.cli.resolve())
