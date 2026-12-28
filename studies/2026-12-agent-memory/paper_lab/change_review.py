"""Replay the fixed release prefix through a genuine integration review on main."""

import argparse
import json
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git
from native_lab.world import command, isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety

from .accumulation import CALENDAR, PTR, text_ok
from .collect import sha, write
from .design import ROOT
from .routes import prepare
from .score import get, lines
from .workspace import CLI

P = ROOT / "paper"
TIERS = ("proposed", "confirmed")


def invoke(repo, env, *args):
    return json.loads(command(repo, env, CLI, *args, "--json"))


def add_at_release(mirror, repo, stores, w):
    locations = w["wider"]["registered"]
    assert w["wider"]["written"] == bool(locations)
    if not locations:
        return None
    for location in locations:
        name = location.rsplit(":", 1)[0]
        path = repo / name
        assert text_ok(name) and path.resolve() == path and path.is_file()
        assert git(mirror, "show", w["commit"] + ":" + name) == path.read_bytes()
    text = PTR.format(slot=w["slot"], short=w["commit"][:11])
    assert digest(text.encode()) == w["wider"]["tag"]
    for tier, env in stores.items():
        row = invoke(repo, env, "link", *locations, "--reason", text)
        assert row["tier"] == "proposed" and len(row["adjusted"]) == w["wider"]["adjusted"]
        if tier == "confirmed":
            result = invoke(repo, env, "confirm", row["id"], "--expect", row["token"])
            assert result["tier"] == tier and result["id"] == row["id"]
    return text


def review(repo, env, parent, tier, written, *, call=invoke):
    result = call(repo, env, "review", "HEAD^1..HEAD", "--max-rows", "all")
    assert result["selection"]["base"] == parent
    assert result["counts"]["mems"] == len(result["mems"])
    assert not result.get("branch_retirements") and result["rule"] == "lines-bytes-v1"
    track = {}
    for m in result["mems"]:
        code = written[m["reason"]]
        assert code not in track and m["scope"] == "global" and m["tier"] == tier
        assert m["sections"] and set(m["sections"]) <= {"proposals", "raises"}
        assert isinstance(m["content_unchanged"], bool)
        track[code] = dict(
            raised="raises" in m["sections"],
            unchanged=m["content_unchanged"],
            unresolved=sum(s["resolution"] != "resolved" for s in m["sides"]),
            total=len(m["sides"]),
        )
    assert sum(x["raised"] for x in track.values()) == result["counts"]["raises"]
    assert len(track) == result["counts"]["proposals" if tier == "proposed" else "raises"]
    return track


def run(mirror, project, by_task):
    name = project["project"]
    jobs = defaultdict(list)
    for reader in project["readers"]:
        key = reader["id"]
        w = by_task[key]
        assert w["project"] == name and w["tree"] == "checked"
        jobs[reader["index"]].append((key, w["commit"]))
    safe = {}

    def check(rev):
        if rev not in safe:
            safe[rev] = safety(mirror, rev)
        return safe[rev]

    out = dict(project=name, registered=[], changes=[])
    with tempfile.TemporaryDirectory(prefix="prior-review-") as tmp:
        root = Path(tmp).resolve()
        first = project["readers"][0]["commit"]
        assert check(first) == "checked"
        repo, g = prepare(root, mirror, set(), first)
        g("config", "maintenance.auto", "false")
        g("sparse-checkout", "disable")
        stores = {tier: isolated(root / tier) for tier in TIERS}
        written = {}
        paths = {}

        def visit(rev):
            g("checkout", "-qB", "main", rev)
            assert g("rev-parse", "HEAD").strip() == rev
            assert not any(x.startswith("S ") for x in g("ls-files", "-t").splitlines())

        previous = None
        for n in range(1 + len(project["writers"])):
            if n:
                w = project["writers"][n - 1]
                assert check(w["commit"]) == "checked"
                if previous:
                    g("merge-base", "--is-ancestor", previous, w["commit"])
                visit(w["commit"])
                previous = w["commit"]
                message = add_at_release(mirror, repo, stores, w)
                if message:
                    assert message not in written
                    written[message] = w["slot"]
                    out["registered"].append(w["slot"])
                    paths[w["slot"]] = {p.rsplit(":", 1)[0] for p in w["wider"]["registered"]}
            for key, merge in jobs[n]:
                parent = g("rev-parse", merge + "^1").strip()
                if previous:
                    g("merge-base", "--is-ancestor", previous, parent)
                row = dict(id=key, prior=n, parent=parent, head=merge, tree=check(parent))
                out["changes"].append(row)
                assert check(merge) == "checked"
                if row["tree"] != "checked":
                    continue
                touched = set(
                    g("diff", "--name-only", "--no-ext-diff", "--no-renames", "-z", parent, merge)
                    .rstrip("\0")
                    .split("\0")
                )
                row["paths"] = sorted(touched.intersection(set().union(*paths.values())))
                row["files"] = sorted(q for q, v in paths.items() if v & touched)
                visit(parent)
                before = invoke(repo, stores["confirmed"], "drift", "--all", "--max-rows", "all")
                row["pending"] = sorted(
                    {written[m["reason"]] for d in before["groups"] for m in d["raises"]}
                )
                visit(merge)
                for tier, env in stores.items():
                    row[tier] = review(repo, env, parent, tier, written)
                if len(out["changes"]) % 25 == 0:
                    print(name, len(out["changes"]), "of", len(project["readers"]), flush=True)
    return out


def replay(folder, workers, only):
    folder.mkdir(exist_ok=True, parents=True)
    readers = [json.loads(s) for s in (P / "accumulation.jsonl").read_text().splitlines()]
    by_task = {
        r["id"]: r
        for r in map(json.loads, CALENDAR.read_text().splitlines())
        if r["role"] == "writer" and r["tree"] == "checked"
    }
    assert sha(CLI) == "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
    mirrors = {name: path.resolve() for name, path, _ in repositories(RAW)}
    assert len(by_task) == 952 and len(readers) == 51
    if only:
        readers = [r for r in readers if r["project"] in only]
        assert len(readers) == len(set(only))

    def collect(project):
        name = project["project"]
        path = folder / (name.replace("/", "__") + ".json")
        if not path.exists():
            print("Review", name, len(project["readers"]), flush=True)
            write(path, run(mirrors[name], project, by_task))
        record = get(path)
        assert name == record["project"] and len(record["changes"]) == len(project["readers"])
        print("Complete", name, flush=True)
        return record

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(collect, sorted(readers, key=lambda r: -len(r["readers"]))))
    if not only:
        lines(P / "changes.jsonl", sorted(results, key=lambda r: r["project"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    p.add_argument("--only", nargs="+")
    a = p.parse_args()
    replay(a.out, a.workers, a.only)
