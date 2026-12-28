"""Two same-text portfolios. One issue search and one edit search per assignment."""

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety
from review.site_frame import M3M
from review.writer_frame import assignments, calendar, results

from .accumulation import pickup, replica
from .collect import sha, write
from .integration_author import BASE, output, parse_output
from .packets import tag
from .predict_replay import CLI, observe, run
from .prospective import P
from .score import get, lines
from .site_delivery import rows


def positions():
    agendas = {r["id"]: r for r in rows("issue-locations")}
    original = rows("accumulation")
    assert len(agendas) == 952 and len(original) == 51
    for group in original:
        for later in group["readers"]:
            request = agendas.pop(later["id"])
            assert request["commit"] == later["commit"] and request["project"] == group["project"]
            later["cells"] = [
                dict(c, origin=key)
                for key, locations in (("issue", request["cells"]), ("edit", later["cells"]))
                for c in locations
            ]
        yield group
    assert not agendas


def choices(root, authors):
    plan = assignments(authors)
    decisions = results(authors, plan)[0]
    options = {}
    for k, w in authors.items():
        h = decisions[k]
        if h["status"] != "save":
            options[k] = (None, "")
            continue
        path = output(root, plan[k])
        assert sha(path) == h["receipt"]
        fields, text = parse_output(w, get(path))
        assert all(h[m] == v for m, v in fields.items())
        options[k] = (h["location"], text)
    return options


def signature(cells):
    return tag(
        json.dumps(
            [{k: s[k] for k in ("origin", "path", "start", "end", "sha")} for s in cells],
            sort_keys=True,
            separators=(",", ":"),
        )
    )


def probe(repo, env, book, cells):
    views = {}
    with tempfile.TemporaryDirectory(dir=env["TMPDIR"]) as folder:
        for kind in ("issue", "edit"):
            scoped = [c for c in cells if c["origin"] == kind]
            clone = replica(env, Path(folder) / kind)
            result = observe(repo, clone, book, scoped)
            for place, item in zip(scoped, result["probes"], strict=True):
                item["full"] = pickup(repo, clone, place["path"], book)
            views[kind] = result
    assert views["issue"]["states"] == views["edit"]["states"]
    assert views["issue"]["unsettled"] == views["edit"]["unsettled"]
    return dict(
        states=views["issue"]["states"],
        unsettled=views["issue"]["unsettled"],
        **{k: v["probes"] for k, v in views.items()},
    )


def project(group, source, authors, actions):
    for rev in {x["commit"] for x in group["writers"] + group["readers"]}:
        assert safety(source, rev) == "checked"
    raw = run(group, source, authors, actions, probe=probe)
    for step in raw["readers"]:
        step["windows"] = signature(step.pop("cells"))
    return dict(cli=M3M, **raw)


def replay(root, workers, test):
    assert sha(CLI) == M3M
    authors = calendar()[0]
    agenda = list(positions())
    repos = {name: path.resolve() for name, path, _ in repositories(RAW)}
    if test:
        # Identical site, including a double-quoted condition. No participant data.
        words = 'If only "name" is supplied, preserve the parent fallback. Verify both variants.'
        actions = {k: ((0, words) if w["menu"] else (None, "")) for k, w in authors.items()}
        for g in agenda:
            if g["project"] not in (
                "projectevergreen/wcc",
                "absinthe-graphql/absinthe",
                "apple/swift-argument-parser",
            ):
                continue
            h = project(g, repos[g["project"]], authors, actions)
            for w in h["writers"]:
                assert w["chosen"] == w["first"]
            for old, s in zip(g["readers"], h["readers"], strict=True):
                for kind in ("issue", "edit"):
                    a, b = s["chosen"][kind], s["first"][kind]
                    assert len(a) == len(b)
                    for x, y in zip(a, b, strict=True):
                        assert all(
                            x[f] == y[f] for f in ("read", "opening", "lookup", "full", "mention")
                        )
                assert [z["lookup"] for z in s["chosen"]["edit"]] == [
                    z["lookup"] for z in old["first"]["probes"]
                ]
            print("Checked historical probe", len(h["readers"]), "openings", flush=True)
        return
    actions = choices(root, authors)
    store = root / BASE / "replay"
    store.mkdir(exist_ok=True, parents=True)

    def stage(g):
        name = g["project"]
        dest = store / (name.replace("/", "__") + ".json")
        ident = tag(json.dumps([[z["id"], actions[z["id"]]] for z in g["writers"]]))
        if not dest.exists():
            write(dest, dict(ident=ident, data=project(g, repos[name], authors, actions)))
        frozen = get(dest)
        assert frozen["ident"] == ident and frozen["data"]["project"] == name
        print("Finished history", name, len(g["readers"]), "openings", flush=True)
        return frozen["data"]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        chunks = list(pool.map(stage, sorted(agenda, key=lambda g: -len(g["readers"]))))
    order = {g["project"]: i for i, g in enumerate(agenda)}
    lines(P / "author-replay.jsonl", sorted(chunks, key=lambda g: order[g["project"]]))
    print("Completed", len(chunks), "project histories")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", default=Path(".."), type=Path)
    p.add_argument("--test", action="store_true")
    p.add_argument("--workers", type=int, choices=[1, 2], default=2)
    a = p.parse_args()
    replay(a.root.resolve(), a.workers, a.test)
