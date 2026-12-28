"""Recreate selected returns with one isolated registration at a time."""

import json
import tempfile
from collections import defaultdict
from pathlib import Path

from native_lab.world import command, isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety
from review.author_locality import CHANNELS, P, panel, search, validate

from .accumulation import check_read, pickup, replica, text_ok
from .collect import sha, write
from .predict_replay import CLI, observe, register
from .prospective import record
from .routes import prepare
from .scope import far
from .score import get, lines
from .writer_replay import choices, positions


def read_alone(repo, env, cell, words, slot):
    book = {words: slot}
    with tempfile.TemporaryDirectory(dir=env["TMPDIR"]) as root:
        clone = replica(env, Path(root) / "single")
        (r,) = observe(repo, clone, book, [dict(cell)])["probes"]
        r["full"] = pickup(repo, clone, cell["path"], book)
        for k in CHANNELS:
            assert r[k] in ([], [slot])
            r[k] = int(slot in r[k])
        validate(r)
        return r


def visit(t, repo, g, env, w, words, entry):
    k = t["earlier"]
    result = dict(
        id=t["id"],
        earlier=k,
        binary=search.M3M,
        stamp=search.digest(search.encode(t)),
        saved=entry["saved"],
        probes=[],
    )
    assert entry["tag"] == t["reason"]
    if not entry["saved"]:
        return result
    assert entry["registered"] == [t["registered"]]
    rev = t["reader"]
    g("merge-base", "--is-ancestor", w["commit"], rev)
    g("checkout", "-qB", "main", rev)
    assert g("rev-parse", "HEAD").strip() == rev
    status = json.loads(command(repo, env, CLI, "status", "--json"))
    (mem,) = status["proposed"]["entries"]
    assert mem["reason"] == words
    (s,) = mem["sides"]
    result.update(
        reason=entry["tag"],
        registered=t["registered"],
        state=s["resolution"],
        drift=int(bool(s.get("drifted"))),
    )
    for p in t["probes"]:
        cell = p["cell"]
        check_read(repo, env, dict(cell))
        raw = (repo / cell["path"]).read_bytes()
        size = raw.count(b"\n") + int(not raw.endswith(b"\n"))
        remote = far(cell, size)

        def view(c):
            return read_alone(repo, env, c, words, t["slot"])

        result["probes"].append(
            dict(
                index=p["index"],
                cell=cell,
                size=size,
                comparison=remote,
                alone=view(cell),
                far=view(remote) if remote else None,
            )
        )
    return result


def project(mirror, agenda, scheduled, authors, messages, dest):
    grouped = defaultdict(list)
    for t in scheduled:
        grouped[t["earlier"]].append(t)
    dates = {authors[k]["commit"] for k in grouped} | {t["reader"] for t in scheduled}
    dates.add(agenda["readers"][0]["commit"])
    assert all(safety(mirror, rev) == "checked" for rev in sorted(dates))
    files = {c["path"] for r in agenda["readers"] for c in r["cells"]}
    files.update(p.rsplit(":", 1)[0] for w in agenda["writers"] for p in authors[w["id"]]["spans"])
    assert all(text_ok(n) for n in files)
    with tempfile.TemporaryDirectory(prefix="one-attachment-") as tmp:
        root = Path(tmp).resolve()
        basic = {n for n in files if " " not in n}
        repo, g = prepare(root, mirror, basic, agenda["readers"][0]["commit"])
        g("config", "maintenance.auto", "false")
        if files != basic:
            (repo / ".git/info/sparse-checkout").write_text(
                "".join("/" + n + "\n" for n in sorted(files))
            )
            g("read-tree", "-mu", "HEAD")
        for k, tasks in grouped.items():
            w = authors[k]
            out = dest / (w["slot"] + ".json")
            if out.exists():
                continue
            j, body = messages[k]
            words = record(w, body)
            g("checkout", "-qB", "main", w["commit"])
            assert g("rev-parse", "HEAD").strip() == w["commit"] and j is not None
            env = isolated(root / w["slot"])
            saved = register(repo, env, mirror, w, j, words)
            write(out, [visit(t, repo, g, env, w, words, saved) for t in tasks])


def main():
    assert sha(CLI) == search.M3M
    authors = search.calendar()[0]
    root = P.parent.parent
    dest = root / "one-attachment"
    dest.mkdir(exist_ok=True)
    rows = panel()
    messages = choices(root, authors)
    agendas = {g["project"]: g for g in positions()}
    mirrors = {name: path.resolve() for name, path, _ in repositories(RAW)}
    complete = []
    for name in sorted({r["project"] for r in rows}):
        tasks = [t for t in rows if t["project"] == name]
        project(mirrors[name], agendas[name], tasks, authors, messages, dest)
        for slot in dict.fromkeys(t["slot"] for t in tasks):
            complete.extend(get(dest / (slot + ".json")))
        print("Checked", name, len(complete), "of", len(rows), flush=True)
    assert len(complete) == len(rows)
    answers = {search.key(r): r for r in complete}
    lines(P / "local-replies.jsonl", [answers[search.key(t)] for t in rows])


if __name__ == "__main__":
    main()
