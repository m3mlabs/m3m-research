"""Expand the original attribution to all paths used in each public coding dossier."""

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from replay_lab.timeline import load
from review.path_review import P, labels, read
from review.revisit_lines import LINKS, frame

from .attribution import collect
from .coding import combine
from .collect import write
from .score import get, lines, stable

FOLDERS = {
    "content": "dossiers",
    "exposure": "exposure-docs",
    "path-review": "path-docs",
    "inspection": "inspection-docs",
    "alerts": "alert-docs",
    "issue-screen": "issue-docs",
    "file-control": "control-docs",
}


def collect_all(parent):
    targets = {q["id"] for q in read(P / "inventory.csv")}
    prior = {q["id"]: q for q in read(P / "attribution.jsonl")}
    repos = {n: r.resolve() for n, r, _ in repositories(RAW)}
    tasks = [r for r in load(RAW) if r["id"] in targets]
    assert len(tasks) == len(targets) == 712
    folder = parent / "revisit"
    folder.mkdir(exist_ok=True)

    def one(r):
        before = prior[r["id"]]
        file = folder / (r["id"] + ".json")
        paths = sorted(set(r["paths"] + r["test_paths"]))
        if not file.exists():
            repo = repos[r["repo"]]
            assert r["landing"] == before["head"]
            assert git(repo, "rev-parse", r["landing"] + "^1").decode().strip() == before["parent"]
            fs = [collect(repo, name, before["parent"], before["head"]) for name in paths]
            write(file, dict(id=r["id"], parent=before["parent"], head=before["head"], files=fs))
        saved = get(file)
        assert [f["path"] for f in saved["files"]] == paths
        assert all(saved[k] == before[k] for k in ("id", "parent", "head"))
        same = {v["path"]: v for v in before["files"]}
        for f in saved["files"]:
            if f["path"] in same:
                assert f == same[f["path"]]
        return saved

    all_rows = []
    with ThreadPoolExecutor(2) as pool:
        for item in pool.map(one, tasks):
            all_rows.append(item)
            if len(all_rows) % 40 == 0:
                print("Checked", len(all_rows), flush=True)
    lines(P / "revisit-lines.jsonl", sorted(all_rows, key=lambda q: q["id"]))
    print("Finished", len(all_rows))


LIST = "revisit.jsonl"


def anchors(doc, targets):
    selected = {(path, n) for path, n in targets}
    cited = []
    current = old = None
    for j, s in enumerate(doc, 1):
        if s.startswith("diff --git "):
            current = old = None
        elif s.startswith("--- a/") and old is None:
            current = s[6:].split("\t")[0]
        elif s.startswith("@@ "):
            old = int(re.match(r"@@ -(\d+)", s)[1])
        elif old is not None and s.startswith(("-", " ")):
            if s.startswith("-") and (current, old) in selected:
                cited.append([f"L{j}", current, old])
            old += 1
    assert sorted(row[1:] for row in cited) == targets, (cited, targets)
    return cited


def create(folder):
    cases, keys, triggers, _ = frame()
    rows = []
    for n, k in enumerate(keys, 1):
        item = cases[k]
        file = folder.parent / FOLDERS[item["reading"]] / f"{int(item['number']):03}.json"
        raw = file.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == item["sha256"]
        packet = json.loads(raw)
        assert all(
            packet[t] == item[t]
            for t in ("id", "earlier", "earlier_commit", "later_commit", "checkout")
        )
        row = {c: item[c] for c in LINKS}
        row.update(number=n, removed=anchors(packet["documents"]["L"], triggers[k]))
        stable(folder / f"{n:03}.json", raw.decode())
        rows.append(row)
    lines(P / LIST, rows)
    print("Prepared", len(rows), "pairs")


def verify(folder, start, final):
    briefs = read(P / LIST)
    marks = labels("line-ratings")
    assert 1 <= start <= len(marks) + 1 <= len(briefs) + 1
    if final:
        assert start == 1 and len(briefs) == len(marks)
    rows, cites = combine(marks[start - 1 :], briefs[start - 1 : len(marks)], folder, LIST)
    for r in rows:
        assert set(r["evidence"].split()) & {m for m, *_ in r["removed"]}, r["number"]
    print(len(marks), "of", len(briefs), "checked", len(rows), "pairs", len(cites), "anchors")
    if final:
        lines(P / "revisit-evidence.jsonl", cites)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["collect", "prepare", "verify", "finish"])
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--parent", type=Path, default=P.parent.parent)
    a = p.parse_args()
    folder = a.parent / "line-docs"
    if a.action == "collect":
        collect_all(a.parent)
    elif a.action == "prepare":
        create(folder)
    else:
        verify(folder, a.start, a.action == "finish")
