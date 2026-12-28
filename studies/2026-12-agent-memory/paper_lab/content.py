"""Traceable excerpts for retrospective coding. Never mounted in an agent session."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.opening import assignments
from replay_lab.sources import RAW, repositories
from replay_lab.timeline import load

from .design import ROOT
from .ranking import index
from .score import lines, stable


def read_rows(name):
    with (ROOT / "results" / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def priority(edges, graph, key):
    for label in ("issue_reference", "before_reference", "later_only"):
        if any(e["earlier"] == key and int(e[label]) for e in edges):
            return label
    if any(e["earlier"] == key and e["callable"] for e in graph):
        return "callable"
    if any(e["earlier"] == key and int(e["lines"]) for e in edges):
        return "line"
    return "lexical"


def template():
    names = ("issue_reference", "before_reference", "later_only", "callable", "line", "lexical")
    edges = defaultdict(list)
    graph = defaultdict(list)
    for r in read_rows("replay-relations"):
        edges[r["reader"]].append(r)
    for r in read_rows("replay-cross-file"):
        graph[r["reader"]].append(r)
    ranking = index(RAW / "opening-rankings.jsonl")
    pool = {r["id"] for r in read_rows("replay") if r["in_queue"] == "1"}
    selections = read_rows("replay-review-sample")
    assert len(pool) == 1000 and len(selections) == 127
    for i, r in enumerate(selections, 1):
        key = r["reader"]
        candidates = ranking[key]["bm25"]
        ordered = sorted(
            (names.index(priority(edges[key], graph[key], q)), rank, q)
            for rank, q in enumerate(candidates, 1)
        )
        a, b, c = ordered[0] if ordered else (None, None, None)
        yield dict(
            number=i,
            id=key,
            stratum=r["stratum"],
            earlier=c,
            source=names[a] if c else "empty",
            candidates=len(candidates),
            rank=b,
            scheduled=c in pool if c else None,
            callable=sorted(
                {e["callable"] for e in graph[key] if e["earlier"] == c and e["callable"]}
            ),
        )


@lru_cache(maxsize=4)
def archive(project):
    return json.loads((RAW / "events" / (project.replace("/", "__") + ".json")).read_text())


def material(events):
    out = []
    for e in sorted(events, key=lambda x: (x["kind"] != "issue", x["at"], x["url"])):
        if digest(e["body"].encode()) != e["sha"]:
            raise ValueError("Evidence changed")
        out.append("[" + e["kind"] + "] " + e.get("title", "") + " " + e["url"])
        out.extend(v.strip() for v in e["body"].splitlines() if v.strip())
    return out


def diff(repo, r):
    rev = r["landing"]
    paths = sorted(set(r["paths"] + r["test_paths"]))
    data = git(
        repo,
        "--literal-pathspecs",
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--no-renames",
        "--unified=2",
        rev + "^1",
        rev,
        "--",
        *paths,
    )
    return data.decode(errors="replace").splitlines()


def before(repo, target):
    paths = sorted(set(target["paths"] + target["test_paths"]))
    out = []
    files = set(git(repo, "ls-tree", "-rz", "--name-only", target["base"]).decode().split("\0"))
    for path in paths:
        if path in files:
            content = git(repo, "show", target["base"] + ":" + path)
            if b"\x00" not in content:
                out.append("FILE " + path)
                out.extend(content.decode(errors="replace").splitlines())
    return out


def encode(text):
    return json.dumps(text, ensure_ascii=False, separators=(",", ":")) + "\n"


def prepare(out, selection=None, filename="content.jsonl"):
    out.mkdir(parents=True, exist_ok=True)
    cases = load(RAW)
    old = {r["id"]: r for r in cases}
    now = {r["id"]: r for r in assignments(RAW, cases)}
    repos = {name: repo for name, repo, _ in repositories(RAW)}
    design = list(template() if selection is None else selection)

    def one(job):
        t = now[job["id"]]
        project = t["repo"]
        repo = repos[project]
        events = archive(project)
        documents = {
            "R": material(
                e
                for e in events[t["id"]]
                if e["kind"] in ("issue", "issue_comment") and e["at"] < t["created"]
            ),
            "B": before(repo, t),
            "L": diff(repo, t),
        }
        addition = {}
        if job["earlier"]:
            p = old[job["earlier"]]
            assert p["repo"] == project and p["available"] < t["created"] and p["end"] <= t["start"]
            git(repo, "merge-base", "--is-ancestor", p["landing"], t["base"])
            documents["E"] = material(e for e in events[p["id"]] if e["at"] <= p["available"])
            documents["G"] = diff(repo, p)
            addition = dict(
                earlier_issue=p["issue"],
                earlier_pr=p["pr"],
                earlier_commit=p["landing"],
                age_days=(t["created"] - p["available"]) / 86400,
            )
        data = dict(
            **job,
            project=project,
            checkout=t["base"],
            issue=t["issue"],
            pr=t["pr"],
            later_commit=t["landing"],
            **addition,
        )
        body = encode(dict(**data, documents=documents))
        stable(out / f"{job['number']:03}.json", body)
        return dict(**data, sha256=digest(body.encode()))

    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(one, design))
    lines(ROOT / "paper" / filename, rows)
    print(len(rows), Counter(r["source"] for r in rows))


def load_one(home, number, filename="content.jsonl"):
    packet = (home / f"{number:03}.json").read_text()
    ref = json.loads((ROOT / "paper" / filename).read_text().splitlines()[number - 1])
    if digest(packet.encode()) != ref["sha256"]:
        raise ValueError("Changed dossier")
    return json.loads(packet)


def compact(row, body=125, each=3, width=92):
    docs = row["documents"]
    print("#", row["number"], row["id"], row["earlier"] or "", row["source"], *row["callable"])
    for name in ("E", "G", "R", "L"):
        part = docs.get(name, [])
        if not part:
            continue
        if name in ("E", "R"):
            text = part[0].split(" https://github.com/")[0].replace("[issue] ", "")
            print(name + "1", text[:132])
            if body and len(part) > 1:
                print(name + "2", " ".join(part[1:3])[:body])
            continue
        additions = []
        files = []
        for i, s in enumerate(part, 1):
            if s.startswith("+++ b/"):
                files.append(s[6:])
            elif s.startswith("+") and re.search(r"[a-zA-Z]{3}", s):
                additions.append((i, s[1:].strip()))
        print(name, " ".join(files)[:180])
        if not additions or not each:
            continue
        numbers = (
            sorted(
                set(
                    [
                        0,
                        *range(min(each // 2, len(additions))),
                        len(additions) // 2,
                        len(additions) - 1,
                    ]
                )
            )
            if each >= 3
            else [0]
        )
        for idx in numbers:
            at, s = additions[idx]
            print(f"{name}{at}", s[:width])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--view", nargs="*", type=int)
    a = p.parse_args()
    if a.view:
        for n in a.view:
            compact(load_one(a.out, n))
    else:
        prepare(a.out.resolve())
