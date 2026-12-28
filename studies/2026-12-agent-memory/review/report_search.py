"""Reproduce each query, chronological search index and rank from released counts."""

import argparse
import math
from collections import defaultdict
from itertools import accumulate

if __package__:
    from .citation_patches import index
    from .citation_search import lexical
    from .portfolios import emit, encode
    from .prediction import csv_text
    from .report_frame import P, projects, read
else:
    from citation_patches import index
    from citation_search import lexical
    from portfolios import emit, encode
    from prediction import csv_text
    from report_frame import P, projects, read

LISTS = ("paths", "git", "patch", "talk")
CUTS = 1, 5, 20
ROUTES = LISTS + ("discussion_task", "exact", "landing", "follow", "combined", "combined_exact")


def docs(data, n, words):
    lengths = data["lengths"]
    postings = data["postings"]
    assert len(lengths) == n and all(s >= 0 for s in lengths)
    assert [k for k, v in postings] == sorted(set(k for k, v in postings))
    total = [0] * n
    for k, v in postings:
        assert v and 0 <= k < words
        assert [a for a, b in v] == sorted(set(a for a, b in v))
        for a, b in v:
            assert 0 <= a < n and b > 0
            total[a] += b
    assert all(a <= b for a, b in zip(total, lengths))
    return dict(lengths=lengths, postings=defaultdict(list, postings))


def score(query, table, n, subset=None):
    if not n:
        return []
    if subset is not None:
        assert len(subset) == n
        locations = {i: j for j, i in enumerate(subset)}
        pairs = {
            k: [[locations[i], freq] for i, freq in table["postings"][k] if i in locations]
            for k, _ in query
        }
        table = dict(postings=pairs, lengths=[table["lengths"][i] for i in subset])
    return lexical(dict(pos=n, query=query), table, list(accumulate(table["lengths"][:n])))


def recent(calendar, at):
    paths = {op // 25 for op in calendar[at]}
    return [i for i in range(at - 1, -1, -1) if any(op // 25 in paths for op in calendar[i])]


def location(order, target):
    return order.index(target) + 1 if target in order else 0


def combine(lists, within):
    weights = defaultdict(list)
    first = {}
    for k, seq in lists.items():
        for j, x in enumerate(seq, 1):
            if k == "talk":
                ref = within[x]
                if ref in first:
                    continue
                first[ref] = x
                x = ref
            weights[x].append(1 / (60 + j))
    return sorted(weights, key=lambda x: (-math.fsum(weights[x]), -x)), first


def positive(ranks):
    return min((x for x in ranks if x), default=0)


def readings(examples, lists, within):
    order, top = combine(lists, within)
    sizes = {k + "_choices": len(v) for k, v in lists.items()}
    sizes["combined_choices"] = len(order)
    for n in CUTS:
        git = set(x for k, v in lists.items() if k != "talk" for x in v[:n])
        discussion = lists["talk"][:n]
        sizes["results_" + str(n)] = len(git) + len(discussion)
        sizes["releases_" + str(n)] = len(git | {within[x] for x in discussion})
    for target in examples:
        slot = target["target"]
        ranks = {
            k: location(v, slot if k != "talk" else target["discussion"]) for k, v in lists.items()
        }
        by_task = next((j for j, x in enumerate(lists["talk"], 1) if within[x] == slot), 0)
        ranks["discussion_task"] = by_task
        ranks["landing"] = positive(ranks[k] for k in ("paths", "git", "patch"))
        ranks["follow"] = positive((ranks["landing"], by_task))
        ranks["combined"] = location(order, slot)
        if target["source"] == "git":
            ranks["exact"] = ranks["landing"]
            ranks["combined_exact"] = ranks["combined"] if ranks["landing"] else 0
        else:
            ranks["exact"] = ranks["talk"]
            ranks["combined_exact"] = (
                ranks["combined"] if top.get(slot) == target["discussion"] else 0
            )
        assert not ranks["exact"] or 0 < ranks["follow"] <= ranks["exact"]
        yield dict(**target, **sizes, **ranks)


def replay():
    ranks = read(P / "report-index.jsonl")
    groups = list(projects())
    names = set(t[0] for t in groups)
    assert len(groups) == len(ranks) == 16
    calendars = {
        r["project"]: r
        for k in range(1, 7)
        for r in read(P / f"other-files-{k}.jsonl")
        if r["project"] in names
    }
    totals = []
    for record, (name, events, revs, ids, msg, cases) in zip(ranks, groups):
        assert name == record["project"] and record["event_ids"] == [t["event"] for t in msg]
        by = defaultdict(list)
        for t in cases:
            by[t["pos"]].append(t)
        patch = record["patch"]
        info, queries, bank, lengths, cut = index(patch, name, revs)
        assert list(queries) == sorted(by)
        size = len(patch["hashes"])
        git = docs(record["git"], max(by), size)
        talk = docs(record["talk"], len(msg), size)
        within = {m["event"]: ids[m["task"]] for m in msg}
        calendar = calendars[name]
        assert calendar["tip"] == revs[-1]
        for t in patch["queries"]:
            i = t["pos"]
            time = events[i][1]
            eligible = [j for j, m in enumerate(msg) if m["cut"] < time and within[m["event"]] < i]
            terms = [item[:2] for item in t["terms"]]
            results = score(terms, talk, len(eligible), eligible)
            lists = dict(
                paths=recent(calendar["changes"], i),
                git=score(terms, git, i),
                patch=lexical(queries[i], bank, lengths),
                talk=[msg[eligible[j]]["event"] for j in results],
            )
            for row in readings(by[i], lists, within):
                totals.append(
                    dict(
                        row,
                        cut=int(i in cut),
                        discussion_pool=len(eligible),
                        present=int(row["discussion"] in {msg[x]["event"] for x in eligible}),
                    )
                )
    assert len(totals) == 62 and len({v["rev"] for v in totals}) == 61
    return sorted(totals, key=lambda t: (t["n"], t["pos"]))


def summarize(rows):
    targets = len(set(x["n"] for x in rows))
    physical = {x["rev"]: x for x in rows}
    return dict(
        events=len(rows),
        queries=len(physical),
        cases=targets,
        eligible=sum(v["present"] for v in rows),
        cut=sum(x["cut"] for x in physical.values()),
        sizes={
            str(n): dict(
                results=sum(v[f"results_{n}"] for v in physical.values()),
                releases=sum(v[f"releases_{n}"] for v in physical.values()),
                combined=sum(min(n, v["combined_choices"]) for v in physical.values()),
                **{k: sum(min(n, v[k + "_choices"]) for v in physical.values()) for k in LISTS},
            )
            for n in CUTS
        },
        routes={k: [sum(0 < v[k] <= n for v in rows) for n in CUTS] for k in ROUTES},
    )


def build(write):
    rows = replay()
    result = {
        k: summarize([v for v in rows if fn(v)])
        for k, fn in {
            "all": lambda v: True,
            "first": lambda v: v["first"],
            "from_messages": lambda v: v["earlier"],
            "from_file": lambda v: v["file"] and not v["earlier"],
            "conversation": lambda v: v["source"] == "conversation",
            "git": lambda v: v["source"] == "git",
            "gap": lambda v: v["gap_why"],
            "gap_first": lambda v: v["gap_why"] and v["first"],
            "reason": lambda v: v["why"],
            "no_sushi": lambda v: v["project"] != "fhir/sushi",
        }.items()
    }
    assert result["first"]["events"] == 25 and result["gap"]["cases"] == 3
    emit(P / "report-ranks.csv", csv_text(rows), write)
    emit(P / "report-ranks.json", encode(result), write)
    print(result["all"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    build(p.parse_args().write)
