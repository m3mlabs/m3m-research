"""Hold release volume fixed for the fully assessed union at the issue locations."""

import argparse
from collections import Counter, defaultdict
from itertools import product

if __package__:
    from . import writer_budget as budget
else:
    import writer_budget as budget


def routes():
    authors, assessments, _, _ = budget.calendar()
    dated = defaultdict(list)
    for r in budget.read(budget.P / "site-reach.csv"):
        dated[r["earlier"]].append((r["opened"], r["id"]))
    pool = {(r["id"], r["earlier"]): r for r in budget.read(budget.P / "control-pairs.csv")}
    assert len(pool) == 2522 and pool.keys() <= assessments.keys()
    differences = {p for p, r in pool.items() if assessments[p]["assessment"] != r["assessment"]}
    assert all(int(r["log"]) or int(r["whole_file"]) or int(r["file_index"]) for r in pool.values())
    assert sum(int(r["regional"]) for r in pool.values()) == 912
    for r in budget.subset(
        authors,
        budget.evidence(authors, assessments),
        budget.assess_writers(authors),
        budget.results(authors, budget.assignments(authors))[0],
    ):
        old = r["earlier"]
        pairs = [(k, old) for _, k in sorted(dated[old])[: r["horizon"]]]
        eligible = [p for p in pairs if p in pool]
        counts = Counter()
        for p in eligible:
            for prefix, source in (("", assessments), ("file_", pool)):
                kind = source[p]["assessment"]
                counts[prefix + "union_" + kind] += 1
                if int(pool[p]["regional"]):
                    counts[prefix + "lookup_" + kind] += 1
                    if not int(pool[p]["history"]):
                        counts[prefix + "extra_" + kind] += 1
        assert all(counts["union_" + kind] <= r[kind] for kind in budget.KINDS)
        assert len(eligible) <= len(pairs) - r["unassessed"]
        yield dict(
            r,
            leads=len(eligible),
            changes=sum(p in differences for p in eligible),
            **{
                pre + a + "_" + b: counts[pre + a + "_" + b]
                for pre, a, b in product(
                    ("", "file_"), ("union", "lookup", "extra"), (*budget.KINDS, "uncertain")
                )
            },
        )


def summaries(rows):
    for h, writer in product(budget.HORIZONS, ("qwen", "opus")):
        group = [r for r in rows if r["horizon"] == h]
        visible = [r for r in group if r["leads"]]
        for route in ("any", "union", "conditional", "lookup", "extra"):
            subset = visible if route == "conditional" else group
            leading = "union" if route in ("any", "conditional") else route
            for target in ("leads",) if route == "any" else budget.KINDS:
                key = target if route == "any" else leading + "_" + target
                t = budget.reference(subset, writer, key, h, False)
                other = (
                    budget.reference(subset, writer, "file_" + key, h, False)
                    if route != "any"
                    else t
                )
                yield dict(
                    route=route,
                    missing_elsewhere=t.pop("unknown"),
                    **t,
                    pairs=sum(r[key] for r in subset),
                    union_mismatched=sum(r["changes"] for r in subset),
                    unclear=sum(r[leading + "_uncertain"] for r in subset),
                    file_positive=other["positive"],
                    file_actual=other["actual"],
                    file_random=other["random"],
                )


def main(write):
    scoped = list(routes())
    assert [sum(r["horizon"] == h for r in scoped) for h in budget.HORIZONS] == [844, 680, 507]
    items = list(summaries(scoped))
    assert len(items) == 54
    for name, records in (("author-opportunities", scoped), ("author-routes", items)):
        budget.emit(budget.P / (name + ".csv"), budget.csv_text(records), write)
    print("Assessed routes", len(scoped), "releases with horizon,", len(items), "controls")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
