"""Verify a dated BM25 patch index and compare alternative five-item review lists."""

import argparse
import csv
import json
import math
import re
from bisect import bisect_left
from collections import defaultdict
from itertools import accumulate
from statistics import median

if __package__:
    from .citation_history import PAPER, build, read, sha
    from .citation_routes import comparison, panel_summaries, up_to
    from .citation_search import UNION, lexical, positions, targets
else:
    from citation_history import PAPER, build, read, sha
    from citation_routes import comparison, panel_summaries, up_to
    from citation_search import UNION, lexical, positions, targets

CAP = 262144
FOUR = UNION + ("patch",)
NEW = ("four", "first")
CARRY = ("fusion", "priority", "fresh", "union5")


def choose(n, terms):
    ranked = []
    prev = -1
    for term, freq, df in terms:
        assert term > prev and freq > 0 and 0 <= df <= n
        prev = term
        if df:
            idf = math.log1p((n - df + 0.5) / (df + 0.5))
            ranked.append((-idf * (1 + math.log(freq)), term, idf, df))
    return sorted(ranked)[:32]


def index(record, name, revs):
    jobs = record["queries"]
    last = max(x["pos"] for x in jobs)
    assert record["project"] == name and record["tip"] == revs[last]
    assert record["revisions"] == sha("".join(revs[: last + 1]))
    manifest, keys = record["manifest"], record["hashes"]
    assert record["cap"] == CAP and len(manifest) == last + 1
    assert all(p >= 0 and 0 <= 3 * n <= min(p, CAP) for p, _, n in manifest)
    assert len(keys) == len(set(keys))
    assert all(re.fullmatch("[a-f0-9]{64}", k) for k in keys + [t[1] for t in manifest])
    desired, all_terms, result = {}, set(), {}
    for q in jobs:
        pos = q["pos"]
        assert 0 < pos <= last and q["head"] == revs[pos] and q["diff"] == manifest[pos][1]
        terms = q["terms"]
        assert sum(f for _, f, _ in terms) == manifest[pos][2]
        all_terms.update(w for w, _, _ in terms)
        selected = []
        for _, w, _, df in choose(pos, terms):
            desired[w] = df
            selected.append(w)
        result[pos] = dict(pos=pos, query=[[w, f] for w, f, _ in terms if w in selected])
    assert all_terms == set(range(len(keys)))
    assert [w for w, _ in record["postings"]] == sorted(desired)
    postings = {}
    lengths = [t[2] for t in manifest]
    total = [0] * len(lengths)
    for w, items in record["postings"]:
        assert len(items) == 2 * desired[w]
        post = []
        previous = -1
        for j, f in zip(items[::2], items[1::2]):
            assert previous < j < last and f > 0
            previous = j
            total[j] += f
            post.append([j, f])
        postings[w] = post
    assert all(a <= b for a, b in zip(total, lengths))
    assert list(result) == sorted(set(result)) == [q["pos"] for q in jobs]
    seen = {}
    for q in jobs:
        i = q["pos"]
        for w, f, df in q["terms"]:
            if w in seen:
                prev, count = seen[w]
                assert count < df <= count + i - prev
            seen[w] = i, df
            if w in postings:
                post = postings[w]
                assert bisect_left(post, [i]) == min(df, len(post))
                if df < len(post):
                    assert post[df] == [i, f]
    truncated = [i for i, t in enumerate(manifest) if t[0] > CAP]
    info = dict(
        revisions=len(manifest),
        queries=len(jobs),
        words=len(keys),
        selected=len(postings),
        shortened=len(truncated),
        short_queries=sum(i in result for i in truncated),
        at_cap=sum(t[0] >= CAP for t in manifest),
        queries_at_cap=sum(manifest[i][0] >= CAP for i in result),
    )
    return (
        info,
        result,
        dict(postings=postings, lengths=lengths),
        list(accumulate(lengths)),
        truncated,
    )


def combine(order, patch):
    add = dict(order)
    add["patch"] = {j: r for r, j in enumerate(patch, 1)}
    scores, heads = defaultdict(list), []
    for k in FOUR:
        v = add[k]
        for j, rank in v.items():
            assert rank > 0
            if rank == 1 and j not in heads:
                heads.append(j)
            scores[j].append(1 / (60 + rank))
    merged = sorted(scores, key=lambda j: (-math.fsum(scores[j]), -j))
    lists = dict(patch=patch, four=merged, first=heads + [j for j in merged if j not in heads])
    fresh = set(order["fresh"])
    for k in NEW:
        baseline = lists[k]
        lists[k + "_up"] = (
            [j for j in baseline if j in fresh]
            + sorted(fresh.difference(baseline), reverse=True)
            + [j for j in baseline if j not in fresh]
        )
    union5 = {j for k in FOUR for j, rank in add[k].items() if rank <= 5}
    return lists, union5


def receipts(stem):
    with (PAPER / (stem + ".csv")).open(encoding="utf-8") as f:
        return {(r["later"], r["earlier"]): r for r in csv.DictReader(f)}


def records(pairs, summary):
    index_files = iter(read("patches"))
    controls = receipts("citation-routes")
    claims = receipts("cited-access")
    tasks = targets(pairs)
    for name, revs, i, order, *rest in panel_summaries(pairs):
        if name not in summary:
            entry = next(index_files)
            info, jobs, docs, cumulative, truncated = index(entry, name, revs)
            summary[name] = info
        patch = lexical(jobs.pop(i), docs, cumulative)
        assert all(j < i for j in patch)
        lists, union5 = combine(order, patch)
        ranked = positions(lists)
        assert all(len(ranked[k]) == len(v) for k, v in lists.items())
        costs = {k + "_n": len(v) for k, v in lists.items()}
        fresh = set(order["fresh"])
        costs["all5_n"] = len(union5)
        costs["all5_plus_n"] = len(union5 | fresh)
        for k in NEW:
            costs[k + "_plus_n"] = len(fresh.union(lists[k][:5]))
        for t in tasks.pop((name, i)):
            j = t["old_pos"]
            key = revs[i], revs[j]
            prev = controls.pop(key)
            assert prev["project"] == name
            assert all(int(prev[k]) == order[k].get(j, 0) for k in FOUR[:3] + ("fusion", "fresh"))
            case = claims.pop(key, None)
            if case:
                assert case["index"] == prev["index"]
            ranks = {k: r.get(j, 0) for k, r in ranked.items()}
            out = dict(
                project=name,
                earlier=revs[j],
                later=revs[i],
                pos=i,
                old_pos=j,
                group=prev["group"],
                claim=int(bool(case)),
                missed=int(bool(case) and case["ordinary"] == "0"),
                shortened=int(i in truncated),
                prior_short=bisect_left(truncated, i),
                source_short=int(j in truncated),
            )
            for k in (
                "index",
                "decision",
                "git_limit",
                "rank_limit",
                "unknown",
                "checked",
                "shared_code",
                *CARRY,
                *(field + "_n" for field in CARRY),
            ):
                out[k] = int(prev[k])
            assert out["priority_n"] == len(order["priority"])
            out.update(all5=int(j in union5), all5_plus=int(j in union5 or j in fresh))
            for k in NEW:
                out[k + "_plus"] = int(j in lists[k][:5] or j in fresh)
            yield dict(out, **ranks, **costs)
        if not jobs:
            del entry
    assert not list(index_files) and not tasks and not controls and not claims and not jobs


def evaluate(rows):
    distinct = list({r["later"]: r for r in rows}.values())
    result = dict(
        n=len(rows),
        projects=len({r["project"] for r in rows}),
        queries=len(distinct),
        sources=len({r["earlier"] for r in rows}),
        ranked={},
        sets={},
        changes={},
        effort={},
    )
    for method in ("priority", "fusion", "patch", "four", "first", "four_up", "first_up"):
        result["ranked"][method] = {
            str(n): sum(up_to(method, n)(x) for x in rows) for n in (1, 5, 20)
        }
        result["ranked"][method]["any"] = sum(bool(x[method]) for x in rows)
    for k in (
        "union5",
        "all5",
        "fresh",
        "four_plus",
        "first_plus",
        "all5_plus",
        "shortened",
        "source_short",
        "prior_short",
        "git_limit",
        "rank_limit",
        "checked",
        "unknown",
    ):
        result["sets"][k] = sum(bool(x[k]) for x in rows)
    for k in NEW:
        result["changes"][k] = comparison(rows, up_to("fusion", 5), up_to(k, 5))
        result["changes"][k + "_up"] = comparison(rows, up_to(k, 5), up_to(k + "_up", 5))
        result["changes"][k + "_up20"] = comparison(rows, up_to(k, 20), up_to(k + "_up", 20))
    for k in (
        "priority",
        "fusion",
        "patch",
        "four",
        "first",
        "four_up",
        "first_up",
        "fresh",
        "union5",
        "all5",
        "all5_plus",
        "four_plus",
        "first_plus",
    ):
        counts = sorted(r[k + "_n"] for r in distinct)
        result["effort"][k] = dict(
            total=sum(counts),
            median=median(counts) if counts else None,
            read5=sum(min(5, n) for n in counts),
            read20=sum(min(20, n) for n in counts),
        )
    return result


def report(rows):
    groups = {
        "pairs": rows,
        "sample": [r for r in rows if r["index"]],
        "engineering": [r for r in rows if r["decision"]],
        "undo": [r for r in rows if r["group"] == "B"],
    }
    for name, size in (("engineering", 50), ("undo", 10)):
        claims = [r for r in groups[name] if r["claim"]]
        assert len(claims) == size
        groups[name + "_claims"] = claims
        groups[name + "_gaps"] = [r for r in claims if r["missed"]]
    assert len(groups["engineering_gaps"]) == 22
    assert [len(groups[k]) for k in ("pairs", "sample", "engineering", "undo")] == [
        2420,
        768,
        384,
        87,
    ]
    for name in ("engineering", "engineering_claims", "undo"):
        groups[name + "_checked"] = [
            r for r in groups[name] if not r["rank_limit"] and not r["shortened"]
        ]
        groups[name + "_outside"] = [r for r in groups[name] if r["project"] != "django/django"]
    return {k: evaluate(v) for k, v in groups.items()}


def test():
    order = dict(history={1: 1, 2: 2}, nearby={3: 1}, text={3: 1}, fresh={4: 1, 2: 2, 0: 3})
    out, union = combine(order, [5, 2, 1])
    assert union == {1, 2, 3, 5} and out["first"][:3] == [1, 3, 5]
    assert out["four"][0] == 3 and out["four_up"] == [2, 4, 0] + [j for j in out["four"] if j != 2]
    q = [[2, 1, 1], [4, 1, 1], [8, 4, 0]]
    assert [x[1] for x in choose(3, q)] == [2, 4]
    empty = evaluate([])
    assert set(empty["ranked"]) <= set(empty["effort"])
    assert set(empty["effort"]) == set(CARRY) | set(out) | {
        "all5",
        "all5_plus",
        "four_plus",
        "first_plus",
    }


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    test()
    summary = {}
    rows = list(records(build()[1], summary))
    stats = report(rows)
    stats["projects"] = summary
    stats["corpus"] = {k: sum(x[k] for x in summary.values()) for k in next(iter(summary.values()))}
    assert len(summary) == 50 and stats["corpus"]["queries"] == 1430
    emit_table("citation-patch-ranks", rows, args.write)
    check(
        "citation-patch-summary.json",
        json.dumps(stats, sort_keys=True, indent=2) + "\n",
        args.write,
    )
    print(stats["corpus"], stats["engineering"]["ranked"])
