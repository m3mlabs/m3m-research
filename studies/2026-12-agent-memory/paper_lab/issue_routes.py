"""Rebuild wide linked records on the identical calendar. Vary read locations only."""

import argparse
import json
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git
from log_lab.archive import terms
from native_lab.world import isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety

from .accumulation import inspect, install, inventory, replica, text_ok
from .collect import sha, write
from .git_routes import probe
from .issue_first import P, load_tree
from .ranking import index, lexical
from .routes import prepare
from .score import get, lines
from .site_delivery import BUILD, rows
from .workspace import CLI


def verify_selection(mirror, name, r):
    # Recompute a whole assignment in each project without cross-revision caching.
    events = json.loads((RAW / "events" / (name.replace("/", "__") + ".json")).read_text())
    e = next(t for t in events[r["id"]] if t["kind"] == "issue")
    q = e["title"] + "\n" + e["body"]
    assert digest(q.encode()) == r["query"]
    tree, counts = load_tree(mirror, r["commit"], {})
    assert dict(counts) == r["eligible"]
    candidates = {
        (path, start): bag
        for path, (_, _, item) in tree.items()
        if item
        for start, _, _, _, bag in item[1]
    }
    # Use the reference BM25 function and lexicographically sorted tie breaks.
    ordered = lexical(q, list(candidates), candidates, lambda k: k)
    words = set(terms(q))
    leaders = {}
    for path, start in ordered:
        if words.intersection(candidates[path, start]):
            leaders.setdefault(path, start)
    expected = [(x["path"], x["start"]) for x in r["cells"]]
    assert list(leaders.items())[:3] == expected
    return r["id"]


def ranges(items):
    for s in items:
        file, span = s.rsplit(":", 1)
        yield file, *map(int, span.split("-"))


def run(original, mirror, locations):
    name = original["project"]
    writers = original["writers"]
    visits = original["readers"]
    check = verify_selection(mirror, name, locations[min(r["id"] for r in visits)])
    for h in sorted({e["commit"] for e in visits + writers}):
        assert safety(mirror, h) == "checked"
    schedule = defaultdict(list)
    paths = {path for w in writers for path, _, _ in ranges(w["wider"]["spans"])}
    for r in visits:
        k = r["id"]
        q = locations[k]
        assert q["commit"] == r["commit"] and q["project"] == name
        schedule[r["index"]].append(r)
        paths.update(c["path"] for c in q["cells"])
    assert all(text_ok(p) for p in paths)
    result = dict(project=name, build=BUILD, verified=check, writers=[], readers=[])
    with tempfile.TemporaryDirectory(prefix="issue-stores-") as scratch:
        home = Path(scratch).resolve()
        basic = {p for p in paths if " " not in p}
        repo, g = prepare(home, mirror, basic, visits[0]["commit"])
        g("config", "maintenance.auto", "false")
        if paths != basic:
            (repo / ".git/info/sparse-checkout").write_text(
                "".join("/" + p + "\n" for p in sorted(paths))
            )
            g("read-tree", "-mu", "HEAD")
        env = isolated(home / "store")
        book = {}
        for pos in range(len(writers) + 1):
            if pos:
                w = writers[pos - 1]
                if pos > 1:
                    g("merge-base", "--is-ancestor", writers[pos - 2]["commit"], w["commit"])
                g("checkout", "-qB", "main", w["commit"])
                msg, trace = install(repo, env, mirror, w, list(ranges(w["wider"]["spans"])))
                assert trace == w["wider"], w["id"]
                if trace["written"]:
                    assert msg not in book
                    book[msg] = w["slot"]
                result["writers"].append(dict(id=w["id"], slot=w["slot"], trace=trace))
            for r in schedule[pos]:
                if pos:
                    g("merge-base", "--is-ancestor", writers[pos - 1]["commit"], r["commit"])
                g("checkout", "-qB", "main", r["commit"])
                assert g("rev-parse", "HEAD").strip() == r["commit"]
                picked = locations[r["id"]]
                cells = picked["cells"]
                with tempfile.TemporaryDirectory(dir=home) as snap:
                    state = inspect(repo, replica(env, Path(snap)), book, cells)
                # Git's first-parent attribution is independent of both stores.
                windows = []
                for c in cells:
                    source = git(mirror, "show", r["commit"] + ":" + c["path"])
                    content = source.split(b"\n")
                    block = b"\n".join(content[c["start"] - 1 : c["end"]])
                    if c["end"] < len(content):
                        block += b"\n"
                    assert digest(block) == c["block"]
                    windows.append(probe(mirror, r, c))
                result["readers"].append(
                    dict(id=r["id"], rev=r["commit"], windows=windows, **state)
                )
                if len(result["readers"]) % 20 == 0:
                    print(name, len(result["readers"]), flush=True)
    return result


def main(a):
    access = index(P / "issue-locations.jsonl")
    groups, writers = inventory()
    old = rows("accumulation")
    assert len(old) == len(groups) == 51 and len(access) == 952
    assert sha(CLI) == BUILD
    repos = {k: v.resolve() for k, v, _ in repositories(RAW)}
    a.out.mkdir(exist_ok=True, parents=True)

    def one(study):
        name = study["project"]
        assert [e["slot"] for e in study["writers"]] == [e["slot"] for e in writers[name]]
        assert {e["id"]: e["index"] for e in study["readers"]} == {
            e["id"]: len(e["prior"]) for e in groups[name]
        }
        target = a.out / (name.replace("/", "__") + ".json")
        if not target.exists():
            write(target, run(study, repos[name], access))
        x = get(target)
        assert x["project"] == name and len(x["readers"]) == len(groups[name])
        print("Done", name, len(x["readers"]), flush=True)
        return x

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        trials = list(pool.map(one, old))
    lines(P / "issue-routes.jsonl", trials)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    main(p.parse_args())
