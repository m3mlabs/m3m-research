"""Earlier changes indexed without reading which future jobs revisit them."""

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from field_lab.history import digest, git
from log_lab.archive import terms
from replay_lab.links import source_path
from replay_lab.opening import assignments
from replay_lab.sources import RAW, repositories
from replay_lab.timeline import load

from .design import ROOT


def index(path):
    rows = [json.loads(s) for s in path.read_text().splitlines()]
    value = {r["id"]: r for r in rows}
    if len(value) != len(rows):
        raise ValueError("Duplicate case")
    return value


def diff(repo, t, paths):
    if not paths:
        return b""
    rev = t["landing"]
    return git(
        repo,
        "--literal-pathspecs",
        "diff",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--unified=0",
        rev + "^1",
        rev,
        "--",
        *paths,
    )


def code(repo, t):
    paths = sorted(p for p in set(t["paths"]) if source_path(p))
    patch = diff(repo, t, paths)
    lines = [
        s[1:] for s in patch.splitlines() if s[:1] in (b"+", b"-") and not s.startswith((b"+++", b"---"))
    ]
    body = "\n".join(paths) + "\n" + b"\n".join(lines).decode(errors="replace")
    return terms(body)


def lexical(query, candidates, documents, tie):
    n = len(candidates)
    if not n:
        return []
    mean = sum(documents[k].total() for k in candidates) / n or 1
    freq = Counter(token for k in candidates for token in documents[k])
    query_words = terms(query)

    def score(k):
        doc = documents[k]
        smooth = 1.2 * (0.25 + 0.75 * doc.total() / mean)
        return sum(
            math.log1p((n - freq[t] + 0.5) / (freq[t] + 0.5)) * (2.2 * doc[t] / (doc[t] + smooth))
            for t in query_words
        )

    return sorted(candidates, key=lambda k: (-score(k), tie(k)))


def rank_all(dest):
    records = load(RAW)
    by_id = {r["id"]: r for r in records}
    groups = defaultdict(list)
    for r in assignments(RAW, records):
        groups[r["repo"]].append(r)
    repos = {k: v for k, v, _ in repositories(RAW)}
    ranks = index(RAW / "opening-rankings.jsonl")
    if len(ranks) != 2168:
        raise ValueError("Unexpected population")
    with dest.open("x") as out:
        for name, group in sorted(groups.items()):
            events = json.loads((RAW / "events" / (name.replace("/", "__") + ".json")).read_text())
            needed = sorted(set(k for row in group for k in ranks[row["id"]]["bm25"]))
            docs = {k: code(repos[name], by_id[k]) for k in needed}
            for row in group:
                key = row["id"]
                ranked = ranks[key]
                candidates = ranked["bm25"]
                if not all(
                    by_id[k]["available"] < row["created"]
                    and by_id[k]["repo"] == name
                    and by_id[k]["end"] <= row["start"]
                    for k in candidates
                ):
                    raise ValueError("Future evidence")
                issue = next(e for e in events[key] if e["kind"] == "issue")
                body = issue["title"] + "\n" + issue["body"]
                if issue["at"] >= row["created"] or issue["sha"] != row["body"]:
                    raise ValueError("Altered query")

                def tie(k):
                    return by_id[k]["landing"]

                patches = lexical(body, candidates, docs, tie)
                prior = {k: i + 1 for i, k in enumerate(candidates)}
                text = {k: i + 1 for i, k in enumerate(patches)}
                combined = sorted(
                    candidates, key=lambda k: (-(1 / (60 + prior[k]) + 1 / (60 + text[k])), tie(k))
                )
                print(
                    json.dumps(
                        dict(
                            id=key,
                            repo=name,
                            query=digest(body.encode()),
                            code=patches,
                            combined=combined,
                        ),
                        separators=(",", ":"),
                    ),
                    file=out,
                )
            out.flush()
            if len(group) >= 40:
                print(name, len(group), len(needed), flush=True)


def first(ranking, targets):
    return next((i + 1 for i, k in enumerate(ranking) if k in targets), None)


def score(file):
    # The complete rankings must exist before any judgments are opened.
    alt = index(file)
    source = index(RAW / "opening-rankings.jsonl")
    leads = index(RAW / "opening-leads.jsonl")
    existing = index(RAW / "opening-query-hits.jsonl")
    if not (alt.keys() == source.keys() == leads.keys() == existing.keys()) or len(alt) != 2168:
        raise ValueError("Incomplete")
    import csv

    related = defaultdict(list)
    with (ROOT / "results/replay-relations.csv").open() as f:
        for edge in csv.DictReader(f):
            related[edge["reader"]].append(edge)
    results = []
    for k, row in sorted(alt.items()):
        ranks = {m: (row if m in row else source[k])[m] for m in ("bm25", "recent", "code", "combined")}
        if not all(set(v) == set(ranks["bm25"]) and len(v) == source[k]["n"] for v in ranks.values()):
            raise ValueError("Universe changed")
        targets = {"lines": {w["previous"] for w in leads[k]["witnesses"]}}
        for label in ("issue_reference", "before_reference", "later_only"):
            targets[label] = {e["earlier"] for e in related[k] if int(e[label])}
        rowout = dict(
            id=k,
            repo=row["repo"],
            n=source[k]["n"],
            partition=existing[k]["partition"],
            query=row["query"],
        )
        for label, gold in targets.items():
            live = gold & set(ranks["bm25"])
            rowout[label] = dict(
                total=len(gold), eligible=len(live), **{m: first(v, live) for m, v in ranks.items()}
            )
        assert existing[k]["bm25"] == rowout["lines"]["bm25"]
        assert rowout["lines"]["total"] == rowout["lines"]["eligible"]
        results.append(rowout)
    out = ROOT / "paper/search.jsonl"
    data = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in results)
    if out.exists():
        assert data == out.read_text()
    else:
        out.write_text(data)
    main = [r for r in results if r["n"] >= 20 and r["lines"]["eligible"]]
    assert len(main) == 187
    print(len(main), {m: sum((r["lines"][m] or 10000) <= 5 for r in main) for m in ranks})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--score", action="store_true")
    args = p.parse_args()
    if args.score:
        score(args.out)
    else:
        rank_all(args.out)
