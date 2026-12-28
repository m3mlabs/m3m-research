"""Collect mainline message statistics and exact Git attribution without using the citation labels."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.citation_history import PAPER, build, index_projects, sha

from .attribution import HUNK, collect
from .backrefs import entries, visible
from .collect import write
from .score import get, lines

WORD = re.compile(r"[a-z0-9]{3,}", re.ASCII)
HEX = re.compile(r"[a-f0-9]{7,}")


def tokens(s):
    return Counter(w for w in WORD.findall(s.lower()) if not w.isdigit() and not HEX.fullmatch(w))


def inspect(mirror, parent, head, path):
    result = collect(mirror, path, parent, head)
    patch = git(
        mirror,
        "--literal-pathspecs",
        "diff",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "-U0",
        parent,
        head,
        "--",
        path,
    )
    assert digest(patch) == result["diff"]
    corpus = Counter()
    if result["hunks"]:
        body = patch[HUNK.search(patch).start() :].split(b"\n")
        for row in body:
            if row[:1] in (b"+", b"-"):
                corpus.update(tokens(row[1:].decode(errors="replace")))
        assert sum(ln.startswith(b"-") for ln in body) == result["deleted"]
    return result, corpus


def queries(repo, calendar, sites, revs, subfolder):
    subfolder.mkdir(parents=True, exist_ok=True)
    for j, i in enumerate(calendar["reviews"], 1):
        path = subfolder / (revs[i] + ".json")
        if not path.exists():
            site = sites[i]
            corpus = tokens("\n".join(calendar["paths"][p] for p in site["paths"]))
            files = []
            for p, old, new, limit in site["files"]:
                if limit != "ok":
                    continue
                name = calendar["paths"][p]
                result, add = inspect(repo, revs[i - 1], revs[i], name)
                files.append(result)
                corpus.update(add)
            write(path, dict(pos=i, head=revs[i], parent=revs[i - 1], files=files, terms=corpus))
        d = get(path)
        assert d["head"] == revs[i] and d["parent"] == revs[i - 1]
        yield d
        if j % 100 == 0:
            print(calendar["project"], "attribution", j, "of", len(calendar["reviews"]), flush=True)


def project(repo, calendar, sites, revs, directory, hashes):
    name = calendar["project"]
    # The temporary query counts are derived from the edit only. No contributor text leaves the mirrors.
    tasks = list(queries(repo, calendar, sites, revs, directory / "parts"))
    vocabulary = sorted(set().union(*(d["terms"].keys() for d in tasks)))
    terms = {w: i for i, w in enumerate(vocabulary)}
    postings = [[] for _ in vocabulary]
    lengths = []
    # Restrict every rank to its own prefix in the scorer. Verify the assessor's earlier and later messages separately.
    seen = set()
    for i, (rev, _, body) in enumerate(entries(repo, revs[max(calendar["reviews"])])):
        assert rev == revs[i]
        if rev in hashes:
            assert sha(body) == hashes[rev]
            seen.add(rev)
        if i == max(calendar["reviews"]):
            break
        bag = tokens(visible(body))
        lengths.append(sum(bag.values()))
        for word, count in bag.items():
            if word in terms:
                postings[terms[word]].append([i, count])
    assert hashes.keys() == seen and len(lengths) == max(calendar["reviews"])
    for t in tasks:
        t["query"] = sorted([[terms[w], n] for w, n in t.pop("terms").items()])
    return dict(
        project=name,
        hashes=[sha(w) for w in vocabulary],
        lengths=lengths,
        postings=postings,
        queries=tasks,
    )


def main(root):
    mirrors = {n: m for n, m, _ in repositories(RAW)}
    directory = root / "backrefs" / "search"
    directory.mkdir(parents=True, exist_ok=True)
    hashes = defaultdict(dict)
    for row in (PAPER / "citation-inputs.jsonl").read_text().splitlines():
        r = json.loads(row)
        spec = hashes[r["project"]]
        for when, label in (("earlier", "old_body"), ("later", "new_body")):
            assert spec.setdefault(r[when], r[label]) == r[label]
    out = []
    for i, (cal, sites, revs) in enumerate(index_projects(build()[1]), 1):
        name = cal["project"]
        f = directory / (name.replace("/", "__") + ".json")
        if not f.exists():
            write(f, project(mirrors[name], cal, sites, revs, directory, hashes[name]))
        record = get(f)
        assert record["project"] == name
        out.append(record)
        print(i, "of 50", name, len(record["queries"]), "queries", flush=True)
    lines(PAPER / "citation-search.jsonl", out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    main(p.parse_args().root.resolve())
