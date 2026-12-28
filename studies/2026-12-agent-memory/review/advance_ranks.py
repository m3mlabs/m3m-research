"""Verify every list on the original overlapping work and reconstruct later review rankings."""

import argparse
import json
from bisect import bisect_left
from collections import Counter, defaultdict

if __package__:
    from .advance import read
    from .advance_frame import frame, projects
    from .citation_builds import digest
    from .citation_history import build, index_projects
    from .citation_history import read as earlier
    from .citation_patches import combine, index, receipts
    from .citation_search import PRIMARY, lexical, positions, rank_projects
else:
    from advance import read
    from advance_frame import frame, projects
    from citation_builds import digest
    from citation_history import build, index_projects
    from citation_history import read as earlier
    from citation_patches import combine, index, receipts
    from citation_search import PRIMARY, lexical, positions, rank_projects


def rankings(unit, ordinary, full, restrict=None):
    cal, _, revs = unit
    name = cal["project"]
    info, queries, docs, cumulative, truncated = index(full, name, revs)
    assert list(queries) == cal["reviews"]
    by_pos = {q["pos"]: q for q in ordinary["queries"]}
    for _, _, i, choices, _ in rank_projects([unit], [ordinary], restrict):
        patch = lexical(queries[i], docs, cumulative)
        assert all(j < i for j in patch)
        combined, _ = combine(dict(**positions(choices), fresh={}), patch)
        assert combined["four_up"] == combined["four"] and combined["first_up"] == combined["first"]
        for k in ("four", "patch"):
            choices[k] = combined[k]
        assert tuple(choices) == PRIMARY + ("four", "patch")
        query = by_pos[i]
        words = [(ordinary["hashes"][k], n) for k, n in query["query"]]
        token = digest([choices, words, query["files"], full["manifest"][i]])
        yield i, choices, truncated, info, token


def originals(data):
    # Reconstruct each earlier list from the first collection, with its original
    # vocabulary, prefix counts and last date. Keep the digest of inputs and ranks.
    old = {}
    refs = {r["later"] for r in data[0]}
    ordinary, patches = iter(earlier("search")), iter(earlier("patches"))
    for unit in index_projects(build()[1]):
        for i, _, _, _, token in rankings(unit, next(ordinary), next(patches), refs):
            revision = unit[2][i]
            assert revision in refs and revision not in old
            old[revision] = token
    assert not list(ordinary) and not list(patches) and len(old) == len(refs) == 768
    return old


def runs(data, summary):
    before = originals(data)
    ordinary, patches = iter(read("search")), iter(read("patch"))
    for unit in projects(data):
        cal, _, revs = unit
        name = cal["project"]
        assert name not in summary
        for i, choices, truncated, info, token in rankings(unit, next(ordinary), next(patches)):
            same = before.pop(revs[i], None)
            assert same is None or same == token, (name, i)
            summary[name] = info
            yield unit, i, choices, truncated, token, same is not None
    assert not list(ordinary) and not list(patches) and not before


def insufficient(t):
    return int(
        len(t["files"]) != len(t["production"]) or any(s != "ok" for _, _, _, s in t["files"])
    )


def compare(data, summary):
    references = receipts("citation-patch-ranks")
    targets = defaultdict(list)
    tasks, results = [], []
    for r in data[0] + data[1]:
        targets[r["project"], r["pos"]].append(r)
    for (cal, sites, revs), i, order, truncated, token, common in runs(data, summary):
        name = cal["project"]
        rank = positions(order)
        assert all(len(rank[k]) == len(rows) for k, rows in order.items())
        row = dict(
            project=name,
            pos=i,
            later=revs[i],
            common=int(common),
            signature=token,
            partial=insufficient(sites[i]),
            shortened=int(i in truncated),
            prior_short=bisect_left(truncated, i),
            **{k + "_n": len(v) for k, v in order.items()},
        )
        cited = targets.pop((name, i), [])
        assert not common or len(cited) == 1
        for t in cited:
            j = t["old_pos"]
            assert t["later"] == revs[i] and t["earlier"] == revs[j]
            target = dict(
                project=name,
                pos=i,
                later=revs[i],
                old_pos=j,
                earlier=revs[j],
                source_short=int(j in truncated),
                **{k: v.get(j, 0) for k, v in rank.items()},
            )
            if common:
                ref = references.pop((revs[i], revs[j]))
                for k in ("patch", "four", "fusion"):
                    assert int(ref[k]) == target[k] and int(ref[k + "_n"]) == row[k + "_n"]
                assert row["partial"] == int(ref["git_limit"])
            results.append(target)
        tasks.append(row)
    assert not targets and len(results) == 2171
    return tasks, results


def test():
    site = dict(production=[1], files=[[1, None, None, "ok"]])
    assert not insufficient(site)
    assert insufficient(dict(site, production=[1, 2]))
    assert insufficient(dict(site, files=[[1, None, None, "size"]]))
    assert digest({"a": [1, 2]}) != digest({"a": [2, 1]})


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    test()
    details = {}
    tasks, ranks = compare(frame(), details)
    totals = sum((Counter(v) for v in details.values()), Counter())
    assert len(details) == 67 and totals["queries"] == len(tasks) == 2908
    assert sum(r["common"] for r in tasks) == 768
    emit_table("advance-queries", tasks, a.write)
    emit_table("advance-ranks", ranks, a.write)
    out = dict(projects=details, corpus=totals)
    check("advance-index.json", json.dumps(out, indent=2, sort_keys=True) + "\n", a.write)
    print(totals, "768 complete ranking digests agree.")
