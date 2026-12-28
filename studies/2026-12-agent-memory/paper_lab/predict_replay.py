"""Transport the same release statements using an author-selected and a first link."""

import argparse
import json
import shlex
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from native_lab.world import command, isolated
from replay_lab.sources import RAW, repositories

from .accumulation import check_read, inventory, pickup, replica, text_ok
from .collect import sha, write
from .endpoint import address, attempt, repair
from .packets import tag
from .prospective import P, instructions, record, schedule, score
from .routes import hook, prepare
from .score import get, lines, table
from .workspace import CLI

PROFILES = ("chosen", "first")
SOURCE = P / "accumulation.jsonl"


def register(repo, env, mirror, r, j, message):
    site = r["spans"][j]
    name, span = site.rsplit(":", 1)
    assert text_ok(name)
    location = [(name, *map(int, span.split("-")))]
    assert address(location) == [site]
    p = repo / name
    assert (
        p.is_file()
        and p.resolve() == p
        and p.read_bytes() == git(mirror, "show", r["commit"] + ":" + name)
    )
    rec = dict(requested=site, saved=False, tag=tag(message))
    result = attempt(repo, env, CLI, location, message)
    if result is None:
        location = repair(repo, location)
        rec["retry"] = address(location)
        result = attempt(repo, env, CLI, location, message)
    if result:
        rec.update(saved=True, registered=address(location), adjusted=len(result["adjusted"]))
    return rec


def observe(repo, env, book, cells):
    status = json.loads(command(repo, env, CLI, "status", "--json"))
    assert len(book) == status["proposed"]["count"]
    states = {}
    for m in status["proposed"]["entries"]:
        slot = book[m["reason"]]
        (s,) = m["sides"]
        states[slot] = dict(
            drift=int(bool(s.get("drifted"))), resolved=int(s["resolution"] == "resolved")
        )
    assert len(states) == len(book)
    probes = []
    for i, c in enumerate(cells):
        check_read(repo, env, c)
        name = c["path"]
        args = ["sed", "-n", str(c["start"]) + "," + str(c["end"]) + "p", name]
        output = command(repo, env, *args)
        assert output
        event = {}
        result = hook(repo, env, "release-" + str(i), shlex.join(args), output, detail=event)
        assert result["rc"] == [0, 0]
        scope = f"{name}:{c['start']}-{c['end']}"
        body = " ".join(event["read"].split())
        hits = sorted(k for text, k in book.items() if text in body)
        starts = sorted(k for text, k in book.items() if text in " ".join(event["opening"].split()))
        mentioned = sorted(k for k in book.values() if "Release " + k + " at " in body)
        assert set(hits) <= set(mentioned)
        probes.append(
            dict(
                read=hits,
                lookup=pickup(repo, env, scope, book),
                opening=starts,
                mention=mentioned,
                chars=len(event["read"]),
                reply=tag(event["read"]),
            )
        )
    return dict(states=states, unsettled=status["unsettled_endpoints"]["count"], probes=probes)


def run(project, mirror, inputs, choices, *, probe=observe):
    files = set()
    grouped = defaultdict(list)
    for r in project["readers"]:
        grouped[r["index"]].append(r)
        files.update(c["path"] for c in r["cells"])
    for w in project["writers"]:
        files.update(p.rsplit(":", 1)[0] for p in inputs[w["id"]]["spans"])
    assert all(text_ok(n) for n in files)
    out = dict(project=project["project"], writers=[], readers=[])
    with tempfile.TemporaryDirectory(prefix="writer-path-") as tmp:
        root = Path(tmp).resolve()
        basic = {n for n in files if " " not in n}
        repo, g = prepare(root, mirror, basic, project["readers"][0]["commit"])
        g("config", "maintenance.auto", "false")
        if files != basic:
            (repo / ".git/info/sparse-checkout").write_text(
                "".join("/" + n + "\n" for n in sorted(files))
            )
            g("read-tree", "-mu", "HEAD")
        stores = {a: isolated(root / a) for a in PROFILES}
        books = {a: {} for a in PROFILES}
        for n in range(1 + len(project["writers"])):
            if n:
                w = project["writers"][n - 1]
                k = w["id"]
                r = inputs[k]
                assert (
                    r["spans"] == w["wider"]["spans"]
                    and r["commit"] == w["commit"]
                    and w["slot"] == r["slot"]
                )
                if n > 1:
                    g(
                        "merge-base",
                        "--is-ancestor",
                        project["writers"][n - 2]["commit"],
                        r["commit"],
                    )
                g("checkout", "-qB", "main", r["commit"])
                j, body = choices[k]
                writer = dict(id=k, slot=w["slot"])
                for a in PROFILES:
                    rec = dict(saved=False)
                    if j is not None:
                        assert body and body == " ".join(body.split())
                        text = record(r, body)
                        rec = register(repo, stores[a], mirror, r, j if a == "chosen" else 0, text)
                        if rec["saved"]:
                            assert text not in books[a]
                            books[a][text] = r["slot"]
                    writer[a] = rec
                out["writers"].append(writer)
            for reader in grouped[n]:
                if n:
                    g(
                        "merge-base",
                        "--is-ancestor",
                        project["writers"][n - 1]["commit"],
                        reader["commit"],
                    )
                g("checkout", "-qB", "main", reader["commit"])
                assert g("rev-parse", "HEAD").strip() == reader["commit"]
                row = dict(id=reader["id"], index=n, commit=reader["commit"], cells=reader["cells"])
                with tempfile.TemporaryDirectory(dir=root) as snap:
                    for a in PROFILES:
                        env = replica(stores[a], Path(snap) / a)
                        row[a] = probe(repo, env, books[a], reader["cells"])
                out["readers"].append(row)
    assert len(out["readers"]) == len(project["readers"])
    return out


def replay(folder, workers, check=False):
    inputs = {r["id"]: r for r in schedule()}
    projects, earlier = inventory()
    mirrors = {n: p.resolve() for n, p, _ in repositories(RAW)}
    reference = [json.loads(s) for s in SOURCE.read_text().splitlines()]
    assert len(reference) == len(projects) == 51
    assert sha(CLI) == "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
    for x in reference:
        name = x["project"]
        a = {r["id"]: (r["commit"], len(r["prior"])) for r in projects[name]}
        assert a == {r["id"]: (r["commit"], r["index"]) for r in x["readers"]}
        assert [w["id"] for w in x["writers"]] == [w["id"] for w in earlier[name]]
    if check:
        note = 'In this version the earlier behavior of "test" depends on the selected field. Check the original call.'
        test = {k: (0, note) if x["menu"] else (None, "") for k, x in inputs.items()}
        expect = {"absinthe-graphql/absinthe": 0, "projectevergreen/wcc": 1}
        for x in reference:
            if x["project"] not in expect:
                continue
            sample = run(x, mirrors[x["project"]], inputs, test)
            positive = 0
            for w in sample["writers"]:
                assert w["chosen"] == w["first"]
            for r in sample["readers"]:
                for j, p in enumerate(r["chosen"]["probes"]):
                    q = r["first"]["probes"][j]
                    for route in ("read", "lookup", "mention"):
                        assert p[route] == q[route]
                    ref = next(v for v in x["readers"] if v["id"] == r["id"])["first"]["probes"][j]
                    assert p["read"] == ref["read"] and p["lookup"] == ref["lookup"]
                    positive += len(p["read"])
            assert positive == expect.pop(x["project"])
            print(
                "Matched identical positions on",
                len(sample["readers"]),
                "checkouts.",
                positive,
                "full returns",
            )
        assert not expect
        return
    table(P / "forecast-writers.csv", list(score(folder)))
    choices = {k: instructions(folder, r) for k, r in inputs.items()}
    assert any(v[0] is not None for v in choices.values()) or all(
        r["status"] != "missing" for r in score(folder)
    )
    dest = folder / "returns"
    dest.mkdir(exist_ok=True)

    def collect(x):
        name = x["project"]
        path = dest / (name.replace("/", "__") + ".json")
        lock = tag(json.dumps([choices[w["id"]] for w in x["writers"]]))
        if not path.exists():
            value = run(x, mirrors[name], inputs, choices)
            write(path, dict(data=value, inputs=lock))
        result = get(path)
        assert result["inputs"] == lock and result["data"]["project"] == name
        print("Replayed", name, flush=True)
        return result["data"]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        values = list(pool.map(collect, sorted(reference, key=lambda t: -len(t["readers"]))))
    lines(P / "forecast-replay.jsonl", sorted(values, key=lambda r: r["project"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, choices=[1, 2], default=2)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    replay(a.root, a.workers, a.check)
