"""Try query words one at a time in earlier messages, including absent and costly cases."""

import argparse
import json
import math
import re
from bisect import bisect_left
from statistics import median

if __package__:
    from .advance import read as recent
    from .citation_frame import histories, sha
    from .citation_history import read as past
    from .verify import records, rows
else:
    from advance import read as recent
    from citation_frame import histories, sha
    from citation_history import read as past
    from verify import records, rows


def ordered(query, postings, position):
    prev = -1
    result = []
    for term, count in query:
        prefix = postings[term]
        assert prev < term and count > 0
        prev = term
        n = bisect_left(prefix, position)
        if not n:
            continue
        weight = math.log1p((position - n + 0.5) / (n + 0.5)) * (1 + math.log(count))
        result.append((-weight, term, n, prefix))
    return sorted(result)


def analysis(ranking, earlier, base):
    # Blind list construction first. The evaluator knows the earlier position.
    initial = set(base)
    assert len(initial) == len(base) <= 5
    extra = []
    budget = 0
    for _, _, n, locations in ranking:
        budget += 1
        for j in range(n - 1, -1, -1):
            v = locations[j]
            if v not in initial and v not in extra:
                extra.append(v)
                break
        if len(extra) == 5:
            break
    single = ranking[:1]
    first = [v for _, _, n, p in single for v in reversed(p[max(0, n - 5) : n])]
    replacements = [i for i in first if i not in initial]
    trade = base[:4] + replacements[:1] if replacements else base
    reached = []
    rank = []
    result = dict(
        words=len(ranking),
        first=int(earlier in first),
        extra=int(earlier in extra),
        diverse=int(earlier in initial or earlier in extra),
        trade=int(earlier in trade),
        traded=int(bool(replacements)),
        requests=budget,
        unique=len(extra),
    )
    reads = 0
    for i, (_, _, n, p) in enumerate(ranking, 1):
        matches = p[max(0, n - 5) : n]
        reads += len(matches)
        if earlier in matches:
            reached.append(i)
        j = bisect_left(p, earlier, 0, n)
        if j < n and p[j] == earlier:
            rank.append(n - j)
    for prefix, k in (("one", 1), ("five", 5), ("any", len(ranking))):
        subset = ranking[:k]
        matches = [v for _, _, n, p in subset for v in p[max(0, n - 5) : n]]
        result.update(
            {
                prefix: int(earlier in matches),
                prefix + "_cost": len(matches),
                prefix + "_new": len(set(matches) - initial),
            }
        )
    assert result["first"] == result["one"]
    assert result["any"] == int(bool(reached)) and reads == result["any_cost"]
    result.update(
        reached=min(reached, default=0),
        hits=len(reached),
        deep=int(bool(rank)),
        best=min(rank, default=0),
    )
    return result


def inspect(panel, ordinary, patches, wanted):
    assert panel["project"] == ordinary["project"] == patches["project"]
    assert panel["tip"] == patches["tip"]
    limit = len(ordinary["lengths"])
    assert limit + 1 == len(patches["manifest"])
    queries = {q["head"]: q for q in patches["queries"] if q["head"] in wanted}
    originals = {q["head"]: q for q in ordinary["queries"] if q["head"] in wanted}
    assert originals.keys() == queries.keys() == {q["head"] for q in panel["queries"]}
    basic = {i: [p[0] for p in seq] for i, seq in enumerate(ordinary["postings"])}
    overlap = {h: i for i, h in enumerate(ordinary["hashes"])}
    vocabulary = patches["hashes"]
    indexed = {k for q in panel["queries"] for k, _ in q["query"]}
    additional = dict(panel["extra"])
    observed = {}
    for k in sorted(indexed):
        h = vocabulary[k]
        if h in overlap:
            observed[k] = basic[overlap[h]]
        else:
            observed[k] = additional.pop(k)
            assert observed[k] == sorted(set(observed[k])) and all(
                0 <= v < limit for v in observed[k]
            )
    assert not additional
    for q in panel["queries"]:
        head = q["head"]
        pos = q["pos"]
        assert re.fullmatch("[0-9a-f]{64}", q["tag"])
        assert pos == queries[head]["pos"] == originals[head]["pos"]
        count = {k: c for k, c, _ in queries[head]["terms"]}
        assert all(0 < c <= count[k] for k, c in q["query"])
        patch = ordered(q["query"], observed, pos)
        original = ordered(originals[head]["query"], basic, pos)
        yield q, patch, original, vocabulary


def evaluate():
    catalog = {p["project"]: {v[0]: i for i, v in enumerate(p["events"])} for p in histories()}
    grades = {
        v["later"]: dict(v, batch=k)
        for k in ("citation", "reserve", "advance")
        for v in rows(k + "-readings")
    }
    gaps = {r["later"]: r for r in rows("statement-gaps")}
    more = {t["id"]: t for t in records("slate-depth")}
    queries = records("slates")
    panels = iter(records("literal-terms"))
    count = 0
    for period, reader, label in (("past", past, "patches"), ("recent", recent, "patch")):
        jobs = {r["id"]: r for r in queries if r["period"] == period}
        for ordinary, patches in zip(reader("search"), reader(label)):
            panel = next(panels)
            assert panel["period"] == period
            name = panel["project"]
            ix = catalog[name]
            for q, broad, production, vocab in inspect(panel, ordinary, patches, jobs):
                head = q["head"]
                s = jobs.pop(head)
                mark = grades.pop(head)
                old = s["older"]
                assert name == mark["project"] == s["project"] and mark["earlier"] == old
                entry = gaps.get(head)
                target = ix[old]
                assert target < ix[head] == q["pos"]
                extra = more.pop(head)
                base = [ix[v] for v in extra["twenty"][:5]]
                belongs = target in base
                assert belongs == (1 <= s["original"] <= 5)
                wide = old in extra["twenty"] or any(old in v for v in extra["components"].values())
                tested = bool(entry and int(entry["tested"]))
                gap = bool(tested and not int(entry["direct"]))
                assert (entry is not None) == (mark["category"] in "FCK")
                out = dict(
                    project=name,
                    batch=mark["batch"],
                    index=int(mark["index"]),
                    later=head,
                    earlier=old,
                    grade=mark["grade"],
                    engineering=int(entry is not None),
                    tested=int(tested),
                    gap=int(gap),
                    empty=int(gap and not int(entry["code_sources"])),
                    truncated=s["shortened"],
                    limited=s["limited"],
                    identifier=int(q["object"] or q["pull"]),
                    hit=int(belongs),
                    ten=int(old in extra["twenty"][:10]),
                    wide=int(wide),
                    across=int(any(old in v for v in extra["components"].values())),
                    terms=len(q["query"]),
                )
                for name2, ranking in [("edit", broad), ("prod", production)]:
                    for k, v in analysis(ranking, target, base).items():
                        out[name2 + "_" + k] = v
                out["beyond"] = int(not (wide or out["edit_any"] or out["prod_any"]))
                if head.startswith("6678ee028d"):
                    indices = [i for i, v in enumerate(broad, 1) if vocab[v[1]] == sha("invisible")]
                    (place,) = indices
                    _, _, n, links = broad[place - 1]
                    assert target == links[n - 1] and n == 3
                    out["visibility"] = place
                count += 1
                yield out
        assert not jobs
    assert next(panels, None) is None and count == 2083 and not more and not grades


def summarize(group):
    def n(k):
        return sum(v[k] for v in group)

    keys = "engineering tested gap empty truncated limited identifier hit ten wide across beyond".split()
    out = {k: n(k) for k in keys}
    out.update(n=len(group), projects=len({v["project"] for v in group}))
    for p in ("edit", "prod"):

        def amount(k):
            return n(p + "_" + k)

        def adds(k):
            return sum(v[p + "_" + k] for v in group if not v["hit"])

        cost = [v[p + "_any_new"] for v in group]
        out[p] = dict(
            **{
                k: amount(k)
                for k in (
                    "words trade traded hits requests unique extra diverse one five any "
                    "one_cost five_cost any_cost one_new five_new any_new deep"
                ).split()
            },
            **{k + "_gain": adds(k) for k in ("trade one five any deep").split()},
            loss=sum(v["hit"] and not v[p + "_trade"] for v in group),
            mid=median(cost) if cost else None,
            empty=sum(not v[p + "_words"] for v in group),
            outside=sum(not v["wide"] and v[p + "_any"] for v in group),
        )
    return out


def tabulate(data):
    groups = {}
    for name in ("all", "citation", "reserve", "early", "advance"):
        pool = [
            v
            for v in data
            if name == "all" or v["batch"] == name or name == "early" and v["batch"] != "advance"
        ]
        sets = {
            "frame": pool,
            **{k: [v for v in pool if v[k]] for k in ("engineering", "tested", "gap", "empty")},
        }
        groups[name] = {}
        for k, vals in sets.items():
            groups[name][k] = summarize(vals)
            if k in ("engineering", "gap"):
                for sub in ("identifier", "truncated", "limited", "clean", "other"):
                    reduced = [
                        v
                        for v in vals
                        if (
                            v["project"] != "django/django"
                            if sub == "other"
                            else not (v["identifier"] or v["truncated"] or v["limited"])
                            if sub == "clean"
                            else not v[sub]
                        )
                    ]
                    label = {"clean": "_clean", "other": "_without_django"}.get(
                        sub, "_without_" + sub
                    )
                    groups[name][k + label] = summarize(reduced)
    groups["projects"] = {
        p: summarize([v for v in data if v["engineering"] and v["project"] == p])
        for p in sorted({v["project"] for v in data if v["engineering"]})
    }
    survivors = {v["later"]: v for v in data if v["gap"] and v["beyond"]}
    routes = rows("statement-routes")
    groups["survivors"] = {
        k: dict(
            earlier=v["earlier"],
            project=v["project"],
            deliveries={
                r["arm"] + "_" + r["state"]: [
                    int(r[t]) for t in ["checked", "linked", "repeat", "fresh"]
                ]
                for r in routes
                if r["later"] == k and r["earlier"] == v["earlier"]
            },
        )
        for k, v in survivors.items()
    }
    main = groups["all"]
    assert main["frame"]["n"] == 2083 and main["engineering"]["n"] == 986
    assert main["tested"]["n"] == 197 and main["gap"]["n"] == 60 and main["gap"]["wide"] == 40
    assert main["gap"]["beyond"] == len(survivors)
    return groups


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    data = list(evaluate())
    results = tabulate(data)
    emit_table("literal-search", data, a.write)
    check("literal-search.json", json.dumps(results, indent=2, sort_keys=True) + "\n", a.write)
    print("Literal Git in the sixty statement gaps", results["all"]["gap"])
