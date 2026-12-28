"""Recover each five-item list, including the ones with no reachable selected source."""

import argparse
import json

if __package__:
    from .advance import read as recent
    from .advance_frame import frame, projects
    from .advance_ranks import rankings
    from .citation_frame import build, histories, take
    from .citation_history import index_projects
    from .citation_history import read as old
    from .citation_patches import FOUR, receipts
    from .threads import check
    from .verify import records, rows
else:
    from advance import read as recent
    from advance_frame import frame, projects
    from advance_ranks import rankings
    from citation_frame import build, histories, take
    from citation_history import index_projects
    from citation_history import read as old
    from citation_patches import FOUR, receipts
    from threads import check
    from verify import records, rows


def rederive(depth=None):
    first = build()
    earlier = take(first[1], None)
    later = frame()
    catalog = {r["project"]: r["events"] for r in histories()}
    later_queries = {t["later"]: t for t in rows("advance-queries")}
    queries = [
        ("past", index_projects(first[1]), earlier, old, "patches", "citation-patch-ranks"),
        ("recent", projects(later), later[3], recent, "patch", "advance-ranks"),
    ]
    for group, units, tasks, files, suffix, table in queries:
        original = receipts(table)
        wanted = {r["later"]: r for r in tasks}
        assert len(wanted) == len(tasks)
        for unit, ordinary, patch in zip(units, files("search"), files(suffix)):
            cal, sites, revs = unit
            name = cal["project"]
            entries = catalog[name]
            for i, order, _, _, signature in rankings(unit, ordinary, patch, wanted):
                target = wanted.pop(revs[i])
                j = target["old_pos"]
                head = revs[j]
                matched = original[revs[i], head]
                query = matched if group == "past" else later_queries[revs[i]]
                if group == "recent":
                    assert query["signature"] == signature
                rank = int(matched["four"])
                pool = order["four"]
                assert len(pool) == int(query["four_n"]) and rank == (
                    pool.index(j) + 1 if j in pool else 0
                )
                assert j < i and (target["project"], target["earlier"]) == (name, head)
                assert entries[i][:2] == [revs[i], target["date"]]
                shared = sum(j in cal["histories"][p] for p in sites[i]["paths"])
                assert bool(shared) == (j in order["history"])

                def revision(z):
                    size, key, _ = patch["manifest"][z]
                    assert revs[z] == entries[z][0]
                    return dict(
                        pos=z,
                        head=revs[z],
                        parent=revs[z - 1] if z else "",
                        date=entries[z][1],
                        size=size,
                        patch=key,
                    )

                candidates = [revision(z) for z in pool[:5]]
                assert all(v["pos"] < i for v in candidates)
                if depth is not None:
                    inside = {k: [revs[z] for z in order[k][:5]] for k in FOUR}
                    union = {rev for batch in inside.values() for rev in batch}
                    if group == "past":
                        assert int(matched["all5"]) == (head in union)
                        assert int(matched["all5_n"]) == len(union)
                    depth.append(
                        dict(id=revs[i], components=inside, twenty=[revs[z] for z in pool[:20]])
                    )
                yield dict(
                    id=revs[i],
                    period=group,
                    index=target["index"],
                    project=name,
                    query=revision(i),
                    candidates=candidates,
                    signature=signature,
                    original=rank,
                    shared=shared,
                    older=head,
                    days=target["lag"] // 86400,
                    number=target["number"],
                    disordered=sum(v["date"] >= target["date"] for v in candidates),
                    limited=int(query["git_limit" if group == "past" else "partial"]),
                    shortened=int(query["shortened"]),
                    source_short=int(matched["source_short"]),
                )
        assert not wanted


def verify(slates):
    assert len(slates) == len({r["id"] for r in slates}) == 2083
    for group, n in [("past", 1430), ("recent", 653)]:
        assert {r["index"] for r in slates if r["period"] == group} == set(range(1, n + 1))
    for row in slates:
        ids = [v["head"] for v in row["candidates"]]
        assert len(ids) == len(set(ids)) <= 5
        assert row["query"]["head"] == row["id"] and row["id"] not in ids
        assert (row["older"] in ids) == (0 < row["original"] <= 5)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    depth = []
    result = list(rederive(depth))
    verify(result)
    encoded = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in result)
    check("slates.jsonl", encoded, a.write)
    assert len(depth) == len(result)
    check(
        "slate-depth.jsonl",
        "".join(json.dumps(t, sort_keys=True, separators=(",", ":")) + "\n" for t in depth),
        a.write,
    )
    print(len(records("slates")), "later revisions, four-way search")
