"""Post hoc exposure counts for wider windows and deeper history, with distinct units."""

import argparse
from itertools import product

if __package__:
    from .author_evidence import P, locate, read, scope, verified
else:
    from author_evidence import P, locate, read, scope, verified


def sizes():
    logs = {r["id"]: r for r in read(P / "issue-logs.jsonl")}
    result = []
    lengths = {
        r["id"]: r["words"] for r in read(P / "author-replies.jsonl") if r["status"] == "save"
    }
    contacts = read(P / "author-paths.csv")
    offers = {k: [] for k in logs}
    for r in contacts:
        if r["earlier"] in lengths:
            offers[r["id"]].append((r, lengths[r["earlier"]]))
    for g in read(P / "issue-routes.jsonl"):
        for r in g["readers"]:
            row = dict(id=r["id"], project=g["project"])
            item = logs.pop(r["id"])
            assert item["rev"] == r["rev"] and len(item["logs"]) == len(r["windows"]) == 3
            assert len({c["cell"]["path"] for c in r["windows"]}) == 3
            for limit in (5, 20, 50, 100, None):
                refs = {rev for lst in item["logs"] for rev in lst[:limit]}
                row["log_" + str(limit or "all")] = len(refs)
            for width in (0, 20, 100):
                row["lines_" + str(width)] = sum(
                    min(w["length"], w["cell"]["end"] + width)
                    - max(1, w["cell"]["start"] - width)
                    + 1
                    for w in r["windows"]
                )
            for channel in ("read", "lookup", "full"):
                counts = [w for q, w in offers[r["id"]] if int(q["chosen_issue_" + channel])]
                row[channel + "_notes"] = len(counts)
                row[channel + "_words"] = sum(counts)
            result.append(row)
    assert not logs and len(result) == 952
    return sorted(result, key=lambda r: r["id"])


def projection(opportunities, enroll, route, depth, width):
    ids = {r["id"] for r in enroll}
    cases = [r for r in opportunities if r["id"] in ids]
    assert len(cases) == len(ids)

    def covered(r):
        return (r["depth"] and r["depth"] <= depth) or (
            r["issue_distance"] != "" and r["issue_distance"] <= width
        )

    left = [r for r in enroll if not covered(r)]
    result = dict(route=route, log_depth=depth, expand=width, extra_jobs=len(ids))
    for name in ("all", "those_jobs"):
        pop = opportunities if name == "all" else cases
        result[name + "_lines"] = sum(r["lines_" + str(width)] - r["lines_0"] for r in pop)
        result[name + "_references"] = sum(r["log_" + str(depth)] - r["log_5"] for r in pop)
    return dict(result, **scope(left))


def main(write):
    volume = sizes()
    rows = list(verified())
    table = []
    for route in ("lookup", "full"):
        enrolled = [
            r
            for r in rows
            if r["assessment"] == "preserve"
            and r["strict"]
            and r["issue_" + route]
            and r["support"] == "code"
            and not r["prior"]
            and not r["issue_visible"]
        ]
        for k, w in product((5, 20, 50, 100), (0, 20, 100)):
            table.append(projection(volume, enrolled, route, k, w))
    assert len(table) == 24
    for stem, records in (("author-volume", volume), ("author-alternatives", table)):
        locate.emit(P / (stem + ".csv"), locate.csv_text(records), write)
    print("Opening observations", len(volume), "expansion comparisons", len(table))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
