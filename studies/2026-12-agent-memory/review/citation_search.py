"""Reconstruct dated Git rankings, withholding the review message and the reference."""

import argparse
import math
import re
from bisect import bisect_left
from collections import Counter, defaultdict
from itertools import accumulate

if __package__:
    from .attribution import check
    from .citation_history import WEEK, build, index_projects, read
else:
    from attribution import check
    from citation_history import WEEK, build, index_projects, read

PRIMARY = ("history", "production", "exact", "nearby", "text", "fusion")
UNION = ("history", "nearby", "text")


def corpus(raw, cal):
    n = max(cal["reviews"])
    sizes = raw["lengths"]
    keys = raw["hashes"]
    assert len(sizes) == n and min(sizes) >= 0
    assert len(keys) == len(set(keys)) == len(raw["postings"])
    assert all(re.fullmatch("[a-f0-9]{64}", k) for k in keys)
    total = [0] * n
    for term in raw["postings"]:
        previous = -1
        for i, count in term:
            assert previous < i < n and count > 0
            previous = i
            total[i] += count
    assert all(s <= length for s, length in zip(total, sizes))
    return list(accumulate(sizes))


def lexical(q, docs, lengths):
    n = q["pos"]
    assert n > 0
    mean = lengths[n - 1] / n or 1
    ranked = []
    prev = -1
    for term, freq in q["query"]:
        assert freq > 0 and term > prev
        prev = term
        posting = docs["postings"][term]
        df = bisect_left(posting, [n])
        if df:
            idf = math.log1p((n - df + 0.5) / (df + 0.5))
            ranked.append((-idf * (1 + math.log(freq)), term, idf, df))
    score = defaultdict(list)
    for _, term, idf, df in sorted(ranked)[:32]:
        for i, tf in docs["postings"][term][:df]:
            assert i < n
            denom = tf + 1.2 * (0.25 + 0.75 * docs["lengths"][i] / mean)
            score[i].append(idf * 2.2 * tf / denom)
    return sorted(score, key=lambda k: (-math.fsum(score[k]), -k))


def lines_at(q, revpos):
    counts = [Counter(), Counter()]
    for f in q["files"]:
        arrival = check(f)
        for rad, totals in zip((0, 10), counts):
            for rev, n in arrival[rad].items():
                assert revpos[rev] < q["pos"]
                totals[revpos[rev]] += n
    return [sorted(totals, key=lambda x: (-totals[x], -x)) for totals in counts]


def histories(cal, t, num, key):
    best = {}
    for p in t[key]:
        slots = cal["histories"][p]
        prior = slots[: bisect_left(slots, num)]
        for rank, j in enumerate(reversed(prior), 1):
            if j not in best or best[j] > rank:
                best[j] = rank
    return sorted(best, reverse=True), best


def fuse(choices):
    weights = defaultdict(list)
    for route in UNION:
        for rank, k in enumerate(choices[route], 1):
            weights[k].append(1 / (60 + rank))
    return sorted(weights, key=lambda k: (-math.fsum(weights[k]), -k))


def rankings(pairs, restrict=None):
    yield from rank_projects(index_projects(pairs), read("search"), restrict)


def rank_projects(projects, records, restrict=None):
    archive = iter(records)
    for cal, sites, revs in projects:
        name = cal["project"]
        docs = next(archive)
        assert docs["project"] == name and [q["pos"] for q in docs["queries"]] == cal["reviews"]
        if restrict is not None and not any(q["head"] in restrict for q in docs["queries"]):
            continue
        lengths = corpus(docs, cal)
        pos = {r: i for i, r in enumerate(revs)}
        for q in docs["queries"]:
            if restrict is not None and q["head"] not in restrict:
                continue
            i = q["pos"]
            t = sites[i]
            assert (q["head"], q["parent"]) == (revs[i], revs[i - 1])
            assert [f["path"] for f in q["files"]] == [
                cal["paths"][p] for p, _, _, why in t["files"] if why == "ok"
            ]
            exact, nearby = lines_at(q, pos)
            history, within = histories(cal, t, i, "paths")
            production, in_code = histories(cal, t, i, "production")
            assert set(exact) <= set(nearby) and set(production) <= set(history)
            choices = dict(
                history=history,
                production=production,
                exact=exact,
                nearby=nearby,
                text=lexical(q, docs, lengths),
            )
            choices["fusion"] = fuse(choices)
            assert tuple(choices) == PRIMARY
            assert all(
                len(seq) == len(set(seq)) and all(0 <= k < i for k in seq)
                for seq in choices.values()
            )
            yield cal, sites, i, choices, dict(within=within, in_code=in_code)
    assert not list(archive)


def targets(pairs):
    by_task = defaultdict(list)
    for r in pairs:
        if r["lag"] >= WEEK:
            by_task[r["project"], r["pos"]].append(r)
    assert len(by_task) == 1430
    return by_task


def positions(choices):
    return {k: {v: i for i, v in enumerate(seq, 1)} for k, seq in choices.items()}


def git_rows(pairs):
    tasks = targets(pairs)
    for cal, sites, i, choices, best in rankings(pairs):
        name = cal["project"]
        t = sites[i]
        partial = int(
            len(t["files"]) != len(t["production"]) or any(s != "ok" for _, _, _, s in t["files"])
        )
        order = positions(choices)
        assert not set(order).intersection(best)
        order.update(best)
        sizes = {method + "_n": len(seq) for method, seq in choices.items()}
        first_five = set().union(*(choices[k][:5] for k in UNION))
        for r in tasks.pop((name, i)):
            old = r["old_pos"]
            w = sites[old]
            common = len(set(w["paths"]).intersection(t["paths"]))
            prod = len(set(w["production"]).intersection(t["production"]))
            assert bool(common) == (old in order["history"]) == (old in order["within"])
            assert bool(prod) == (old in order["production"]) == (old in order["in_code"])
            rank = {k: idx.get(old, 0) for k, idx in order.items()}
            assert bool(rank["fusion"]) == any(rank[k] for k in UNION)
            assert (old in first_five) == any(0 < rank[k] <= 5 for k in UNION)
            yield dict(
                project=name,
                later=r["later"],
                earlier=r["earlier"],
                pos=i,
                old_pos=old,
                common=common,
                common_code=prod,
                partial=partial,
                **rank,
                **sizes,
                union5=int(old in first_five),
                union5_n=len(first_five),
            )
    assert not tasks


def test():
    # The future, including the review message, must not enter the vocabulary rank.
    q = dict(pos=3, query=[[0, 2], [1, 3]])
    docs = dict(lengths=[2, 2, 2, 10], postings=[[[0, 1], [1, 1]], [[3, 10]]])
    assert lexical(q, docs, list(accumulate(docs["lengths"]))) == [1, 0]
    docs["postings"][1].append([4, 23])
    assert lexical(q, docs, list(accumulate(docs["lengths"]))) == [1, 0]
    sample = dict(histories=[[0, 2, 4, 5, 9], [0, 5, 6]])
    assert histories(sample, dict(a=[0, 1]), 5, "a") == ([4, 2, 0], {4: 1, 2: 2, 0: 1})
    assert fuse(dict(history=[7, 5], nearby=[5, 7], text=[])) == [7, 5]


if __name__ == "__main__":
    from ticket_paths import emit_table

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    test()
    result = list(git_rows(build()[1]))
    assert len(result) == 2420
    emit_table("citation-git", result, args.write)
    print(len(result), "lagged matches over", len({r["later"] for r in result}), "integrations")
