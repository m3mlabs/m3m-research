"""Measure possible returns for every site in W without creating natural-language advice."""

import argparse
import json
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from native_lab.world import isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety

from .accumulation import check_read, inspect, install, inventory, pickup, replica, text_ok
from .collect import sha, write
from .packets import tag
from .prospective import P, schedule
from .routes import prepare
from .score import get, lines
from .workspace import CLI

BUILD = "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"


def rows(name):
    return [json.loads(line) for line in (P / (name + ".jsonl")).read_text().splitlines()]


def options(r, selected):
    for i, span in enumerate(r["spans"]):
        if selected is not None and selected[r["id"]] != i:
            continue
        path, interval = span.rsplit(":", 1)
        loc = (path, *map(int, interval.split("-")))
        assert text_ok(path) and len(loc) == 3
        slot = r["slot"]
        if selected is None:
            slot = tag(f"site-option|{slot}|{i}")[:16]
        yield i, slot, loc


def regional(repo, env, book, cells):
    found = []
    for cell in cells:
        check_read(repo, env, cell)
        where = f"{cell['path']}:{cell['start']}-{cell['end']}"
        found.append(pickup(repo, env, where, book))
    return found


def run(study, mirror, records, selected):
    # Reuse L's immutable calendar, checking each revision before checkout.
    work = defaultdict(list)
    paths = set()
    writers = study["writers"]
    for r in study["readers"]:
        work[r["index"]].append(r)
        paths.update(c["path"] for c in r["cells"])
    for w in writers:
        q = records[w["id"]]
        assert q["spans"] == w["wider"]["spans"]
        assert (q["commit"], q["slot"]) == (w["commit"], w["slot"])
        paths.update(p.rsplit(":", 1)[0] for p in q["spans"])
    assert all(text_ok(n) for n in paths)
    for h in sorted({r["commit"] for r in writers + study["readers"]}):
        assert safety(mirror, h) == "checked"

    archive = dict(project=study["project"], writers=[], readers=[], cli=BUILD)
    with tempfile.TemporaryDirectory(prefix="placement-") as folder:
        root = Path(folder).resolve()
        plain = {p for p in paths if " " not in p}
        repo, g = prepare(root, mirror, plain, study["readers"][0]["commit"])
        g("config", "maintenance.auto", "false")
        if plain != paths:
            (repo / ".git/info/sparse-checkout").write_text(
                "".join("/" + s + "\n" for s in sorted(paths))
            )
            g("read-tree", "-mu", "HEAD")
        env = isolated(root / "local")
        book = {}
        for n in range(1 + len(writers)):
            if n:
                w = writers[n - 1]
                if n > 1:
                    g("merge-base", "--is-ancestor", writers[n - 2]["commit"], w["commit"])
                g("checkout", "-qB", "main", w["commit"])
                actions = []
                for pos, slot, loc in options(records[w["id"]], selected):
                    message, trace = install(
                        repo, env, mirror, dict(commit=w["commit"], slot=slot), [loc]
                    )
                    if trace["written"]:
                        assert message not in book
                        book[message] = slot
                    actions.append(dict(index=pos, slot=slot, **trace))
                archive["writers"].append(dict(id=w["id"], sites=actions))
            for r in work[n]:
                if n:
                    g("merge-base", "--is-ancestor", writers[n - 1]["commit"], r["commit"])
                g("checkout", "-qB", "main", r["commit"])
                assert g("rev-parse", "HEAD").strip() == r["commit"]
                with tempfile.TemporaryDirectory(dir=root) as snap:
                    method = regional if selected is None else inspect
                    result = method(repo, replica(env, Path(snap)), book, r["cells"])
                archive["readers"].append(dict(id=r["id"], result=result))
                if len(archive["readers"]) % 25 == 0:
                    print(archive["project"], len(archive["readers"]), "of", len(study["readers"]))
    assert len(archive["readers"]) == len(study["readers"])
    return archive


def main(a):
    projects, earlier = inventory()
    raw = {r["id"]: r for r in schedule()}
    assert len(raw) == 898 and sum(len(r["menu"]) for r in raw.values()) == 3248
    trials = rows("accumulation")
    assert len(trials) == len(projects) == 51 and sha(CLI) == BUILD
    selected = None
    if a.mode == "single":
        selected = {}
        for r in rows("site-scores"):
            if r["shift"]:
                continue
            key = r["id"]
            prompt = raw[key]
            assert r["base"] == prompt["input"] and key not in selected
            scores = r["plain"]["logits"]
            assert len(scores) == len(prompt["menu"])
            selected[key] = prompt["menu"][scores.index(max(scores))]
        assert set(selected) == {k for k, v in raw.items() if v["menu"]}
    for trial in trials:
        name = trial["project"]
        assert [(w["slot"], w["commit"]) for w in trial["writers"]] == [
            (w["slot"], w["commit"]) for w in earlier[name]
        ]
        assert {r["id"]: (r["commit"], r["index"]) for r in trial["readers"]} == {
            r["id"]: (r["commit"], len(r["prior"])) for r in projects[name]
        }
    slots = [s for r in raw.values() for i, s, loc in options(r, selected)]
    assert len(set(slots)) == len(slots) == (3248 if selected is None else 867)
    if a.plan:
        print(a.mode, len(slots), "sites", len(trials), "projects")
        return
    mirrors = {n: p.resolve() for n, p, _ in repositories(RAW)}
    target = a.root / a.mode
    target.mkdir(parents=True, exist_ok=True)

    def project(item):
        name = item["project"]
        if a.small and name != "absinthe-graphql/absinthe":
            return None
        path = target / (name.replace("/", "__") + ".json")
        if not path.is_file():
            write(path, run(item, mirrors[name], raw, selected))
        result = get(path)
        assert result["project"] == name and result["cli"] == BUILD
        print("Replayed", a.mode, name)
        return result

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        found = list(pool.map(project, sorted(trials, key=lambda v: -len(v["readers"]))))
    if not a.small:
        lines(P / f"site-{a.mode}.jsonl", sorted(found, key=lambda x: x["project"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("grid", "single"))
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--plan", action="store_true")
    p.add_argument("--small", action="store_true")
    main(p.parse_args())
