"""Separate literal moves from missing text in the original calendar of local stores."""

import argparse
import json
import shlex
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

from native_lab.world import command, isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety
from review.move_sample import BINARY

from . import routes
from .accumulation import LINKS, PTR, check_read, install, replica, seen, text_ok
from .change_review import P, review
from .citation_review import WAIT, invoke
from .collect import sha, write
from .endpoint import attempt
from .scope import parse
from .score import get, lines


def read(name):
    return list(map(json.loads, (P / (name + ".jsonl")).read_text().splitlines()))


def states(m):
    # A plus denotes drift. Both a resolved and a moved selection can drift.
    return [s["resolution"] + ("+" if s.get("drifted") else "") for s in m["sides"]]


def probe(client, repo, env, offered, cells):
    call = partial(invoke, client, repo, env)
    status = call("status")
    assert status["proposed"]["count"] == len(offered)
    value = {offered[t["reason"]]: states(t) for t in status["proposed"]["entries"]}
    assert len(value) == len(offered)

    def lookup(scope):
        result = call("lookup", scope)
        return sorted({offered[v["reason"]] for s in result["sites"] for v in s["raises"]})

    out = []
    for i, c in enumerate(cells):
        check_read(repo, env, c)
        name = c["path"]
        args = ["sed", "-n", f"{c['start']},{c['end']}p", name]
        data = command(repo, env, *args)
        assert data
        event = {}
        result = routes.hook(repo, env, "release-" + str(i), shlex.join(args), data, detail=event)
        assert result["rc"] == [0, 0]
        out.append(
            dict(
                read=seen(event["read"], offered),
                startup=seen(event["opening"], offered),
                lookup=lookup(f"{name}:{c['start']}-{c['end']}"),
                full=lookup(name),
                warning=result["warn"],
                chars=len(event["read"]),
                header=len(event["opening"]),
            )
        )
    return dict(states=value, count=status["unsettled_endpoints"]["count"], probes=out)


def mount(folder, repo, names, opening, full):
    basic = {p for p in names if " " not in p}
    tree, g = routes.prepare(folder, repo, set() if full else basic, opening)
    g("config", "maintenance.auto", "false")
    if full:
        g("sparse-checkout", "disable")
        assert not any(x.startswith("S ") for x in g("ls-files", "-t").splitlines())
    elif basic != names:
        (tree / ".git/info/sparse-checkout").write_text(
            "".join("/" + n + "\n" for n in sorted(names))
        )
        g("read-tree", "-mu", "HEAD")
    return tree, g


def project(mirror, cal, changes, mode, cli, solo):
    by_index = defaultdict(list)
    by_job = {r["id"]: r for r in changes["changes"]}
    writers = {w["slot"]: w for w in cal["writers"]}
    needed = {w["commit"] for w in writers.values()}
    names = {parse(s)[0] for w in writers.values() for s in w["wider"]["spans"]}
    for r in cal["readers"]:
        by_index[r["index"]].append(r)
        names.update(c["path"] for c in r["cells"])
        needed.add(r["commit"])
        change = by_job[r["id"]]
        if mode == "review" and change["tree"] == "checked":
            needed.update([change["parent"], change["head"]])
    assert all(text_ok(n) for n in names)
    assert all(safety(mirror, rev) == "checked" for rev in sorted(needed))

    output = dict(project=cal["project"], rows=[])
    with tempfile.TemporaryDirectory(prefix="address-") as tmp:
        folder = Path(tmp).resolve()
        start = cal["readers"][0]["commit"]
        repo, g = mount(folder, mirror, names, start, mode in ("full", "review"))

        def visit(head):
            assert head in needed
            g("checkout", "-qB", "main", head)
            assert g("rev-parse", "HEAD").strip() == head

        if mode == "single":
            queue = defaultdict(set)
            for r in cal["readers"]:
                for ptr in solo[r["id"]]:
                    queue[ptr].add((r["id"], r["commit"]))
            for slot, jobs in sorted(queue.items()):
                w = writers[slot]
                visit(w["commit"])
                env = isolated(folder / slot)
                msg = PTR.format(slot=slot, short=w["commit"][:11])
                spans = list(map(parse, w["wider"]["registered"]))
                assert attempt(repo, env, cli, spans, msg, timeout=WAIT)
                for task, head in sorted(jobs):
                    visit(head)
                    with tempfile.TemporaryDirectory(dir=folder) as snap:
                        profile = replica(env, Path(snap) / "clone")
                        shot = probe(cli, repo, profile, {msg: slot}, [])
                    output["rows"].append(dict(id=task, slot=slot, states=shot["states"][slot]))
            return output

        policies = ["wider"] if mode == "review" else list(LINKS)
        profiles = {a: isolated(folder / a) for a in policies}
        active = {a: {} for a in policies}
        for i in range(len(writers) + 1):
            if i:
                w = cal["writers"][i - 1]
                visit(w["commit"])
                for k in policies:
                    receipt = {}
                    msg, trace = install(
                        repo,
                        profiles[k],
                        mirror,
                        w,
                        list(map(parse, w[k]["spans"])),
                        client=cli,
                        timeout=WAIT,
                        receipt=receipt,
                    )
                    assert trace == w[k], (cal["project"], w["slot"], k)
                    if not trace["written"]:
                        continue
                    assert msg not in active[k]
                    active[k][msg] = w["slot"]
                    if mode == "review":
                        ok = invoke(
                            cli,
                            repo,
                            profiles[k],
                            "confirm",
                            receipt["id"],
                            "--expect",
                            receipt["token"],
                        )
                        assert ok["tier"] == "confirmed"
            for r in by_index[i]:
                item = dict(id=r["id"])
                if mode == "review":
                    c = by_job[r["id"]]
                    if c["tree"] == "checked":
                        env = profiles["wider"]
                        records = active["wider"]
                        visit(c["parent"])
                        prior = invoke(cli, repo, env, "drift", "--all", "--max-rows", "all")
                        item["pending"] = sorted(
                            {
                                records[m["reason"]]
                                for group in prior["groups"]
                                for m in group["raises"]
                            }
                        )
                        visit(c["head"])

                        def tapped(tree, home, *args):
                            resp = invoke(cli, tree, home, *args)
                            item["states"] = {records[t["reason"]]: states(t) for t in resp["mems"]}
                            return resp

                        item["summary"] = review(
                            repo, env, c["parent"], "confirmed", records, call=tapped
                        )
                else:
                    visit(r["commit"])
                    with tempfile.TemporaryDirectory(dir=folder) as snap:
                        for k in policies:
                            env = replica(profiles[k], Path(snap) / k)
                            item[k] = probe(cli, repo, env, active[k], r["cells"])
                output["rows"].append(item)
                if len(output["rows"]) % 25 == 0:
                    print(mode, cal["project"], len(output["rows"]), flush=True)
    return output


def run(folder, cli, modes, only, workers):
    assert sha(cli) == BINARY
    # Apply only in this operator process. All profiles are disposable.
    routes.CLI = cli
    views = read("accumulation")
    cases = {p["project"]: p for p in read("changes")}
    mirrors = {n: p.resolve() for n, p, _ in repositories(RAW)}
    solo = defaultdict(set)
    for r in read("scope"):
        if r["policy"] == "wider":
            solo[r["id"]].add(r["slot"])
    assert sum(map(len, solo.values())) == 922
    if only:
        views = [v for v in views if v["project"] in only]
        assert len(views) == len(set(only))
    for mode in modes:
        dest = folder / mode
        dest.mkdir(exist_ok=True, parents=True)

        def work(v):
            name = v["project"]
            path = dest / (name.replace("/", "__") + ".json")
            if not path.exists():
                print(mode, name, len(v["readers"]), "openings", flush=True)
                write(path, project(mirrors[name], v, cases[name], mode, cli, solo))
            result = get(path)
            assert result["project"] == name
            return result

        with ThreadPoolExecutor(max_workers=workers) as pool:
            batch = list(pool.map(work, sorted(views, key=lambda v: -len(v["readers"]))))
        if not only:
            assert len(batch) == 51
            lines(P / f"address-{mode}.jsonl", sorted(batch, key=lambda x: x["project"]))
        print(mode, "complete", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--workers", type=int, choices=[1, 2, 3], default=2)
    p.add_argument("--only", nargs="+")
    modes = ["sparse", "review", "full", "single"]
    p.add_argument("--mode", nargs="+", choices=modes, default=modes)
    a = p.parse_args()
    run(a.root.resolve(), a.cli.resolve(), a.mode, a.only, a.workers)
