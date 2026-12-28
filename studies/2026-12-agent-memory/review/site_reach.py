"""Compare one selected site with the full set of measured placements and controls."""

import argparse
import math
from collections import defaultdict

if __package__:
    from .site_choices import LOCATIONS, P, analyze, csv_text, emit, encode
    from .site_frame import frame_for, oracle
else:
    from site_choices import LOCATIONS, P, analyze, csv_text, emit, encode
    from site_frame import frame_for, oracle

FIELDS = ("first", "deployed", "hook", "file", "regional") + tuple("pick_" + k for k in LOCATIONS)
CATEGORIES = ("preserve", "revise")


def expected(group):
    # At the same reader each prior release draws independently. For the same
    # release a single site is fixed at all visits. These have different unions.
    per_job = defaultdict(list)
    reachable = defaultdict(set)
    sizes = {}
    weights = []
    for r in group:
        size = r["size"]
        k = r["earlier"]
        assert sizes.setdefault(k, size) == size
        reachable[k].update(r["hits"])
        p = len(r["hits"]) / (size or 1)
        per_job[r["id"]].append(p)
        weights.append(p)
    return dict(
        n=round(math.fsum(weights), 6),
        jobs=round(math.fsum(1 - math.prod(1 - p for p in group) for group in per_job.values()), 6),
        releases=round(math.fsum(len(hits) / (sizes[k] or 1) for k, hits in reachable.items()), 6),
    )


def count(rows):
    return dict(
        n=len(rows), jobs=len({r["id"] for r in rows}), releases=len({r["earlier"] for r in rows})
    )


def subset(group):
    rows = {k: count([r for r in group if r[k]]) for k in FIELDS}
    rows["opportunity"] = count(group)
    rows["any_site"] = count([r for r in group if r["hits"]])
    rows["zero_options"] = count([r for r in group if not r["size"]])
    rows["fixed_best"] = oracle(group)
    rows["multiple"] = count([r for r in group if r["size"] > 1])
    rows["every_site"] = count([r for r in group if r["size"] and len(r["hits"]) == r["size"]])
    rows["uniform"] = expected(group)
    assert rows["any_site"]["n"] >= rows["fixed_best"] >= rows["pick_plain"]["n"]
    return rows


def describe(group):
    # Alternative ranks of a single site are scored in the same all-site matrix.
    # Efficacy of the winner uses a separate store, preserving disagreement.
    opportunity = [r for r in group if 0 < len(r["hits"]) < r["size"]]
    unseen = [r for r in group if not r["search"]]
    x = subset(group)
    out = dict(
        full=x,
        missed_by_search=subset(unseen),
        sensitive=subset(opportunity),
        search=count([r for r in group if r["search"]]),
        combined={},
    )
    for k in FIELDS:
        out["combined"][k] = count([r for r in group if r["search"] or r[k]])
        assert out["combined"][k]["n"] == out["search"]["n"] + out["missed_by_search"][k]["n"]
    return out


def per_project(people, name):
    by_name = defaultdict(list)
    for r in people:
        by_name[r["project"]].append(r)
    rows = []
    for key, group in sorted(by_name.items()):
        rows.append(
            dict(
                project=key,
                kind=name,
                opportunities=len(group),
                earlier=count(group)["releases"],
                jobs=count(group)["jobs"],
                placement_matters=sum(0 < len(x["hits"]) < x["size"] for x in group),
                uniform=expected(group)["n"],
                best=oracle(group),
                any_site=sum(bool(x["hits"]) for x in group),
                **{k: sum(x[k] for x in group) for k in FIELDS},
            )
        )
    return rows


def comparisons(table):
    n = sum(t["opportunities"] for t in table)
    out = {}
    for k in FIELDS + ("uniform", "any_site", "best"):
        if k == "deployed":
            continue
        delta = [t["deployed"] - t[k] for t in table]
        omitted = [
            round(100 * (math.fsum(delta) - d) / (n - t["opportunities"]), 6)
            for d, t in zip(delta, table)
            if n > t["opportunities"]
        ]
        out[k] = dict(
            n=n,
            projects=len(table),
            total=round(math.fsum(delta), 6),
            equal_pp=round(
                100 * math.fsum(d / t["opportunities"] for d, t in zip(delta, table)) / len(table),
                6,
            ),
            omitted_pp=[min(omitted), max(omitted)] if omitted else [],
        )
    return out


def all_results(cases):
    sections = {
        "total": cases,
        "unknown": [v for v in cases if not v["reviewed"]],
        "reviewed": [v for v in cases if v["reviewed"]],
    }
    result = {key: describe(group) for key, group in sections.items()}
    project = []
    for key in CATEGORIES:
        group = [v for v in cases if v["decision"] == key]
        result[key] = describe(group)
        table = per_project(group, key)
        project.extend(table)
        result[key]["project_comparison"] = comparisons(table)
    for x in ("total", "unknown", "reviewed", *CATEGORIES):
        s = result[x]
        assert (
            s["sensitive"]["opportunity"]["n"] + s["full"]["every_site"]["n"]
            == s["full"]["any_site"]["n"]
        )
    for k in FIELDS:
        assert (
            sum(result[x]["full"][k]["n"] for x in ("unknown", "reviewed"))
            == result["total"]["full"][k]["n"]
        )
    return result, project


def main(write):
    scores = analyze(False)
    cases, checks = frame_for(scores)
    summary, groups = all_results(cases)
    summary["checks"] = checks
    out = []
    for r in cases:
        out.append({**r, "hits": " ".join(map(str, sorted(r["hits"])))})
    emit(P / "site-reach.csv", csv_text(out), write)
    emit(P / "site-contrasts.csv", csv_text(groups), write)
    emit(P / "site-results.json", encode(summary), write)
    print("Checks", checks)
    for label in ("preserve", "revise", "unknown", "total"):
        stats = summary[label]["full"]
        print(label, [(k, stats[k]["n"]) for k in FIELDS + ("uniform", "any_site")])
        print("Best one site", stats["fixed_best"])


def self_test():
    # Two locations cover the same job through different releases. Each
    # release branches across two jobs. There are four equiprobable policies.
    fixture = [
        dict(id="a", earlier="x", hits={0}, size=2),
        dict(id="a", earlier="y", hits={1}, size=2),
        dict(id="b", earlier="x", hits={1}, size=2),
        dict(id="c", earlier="y", hits={1}, size=2),
        dict(id="d", earlier="z", hits=set(), size=0),
    ]
    assert expected(fixture) == dict(n=2, jobs=1.75, releases=1.5)
    assert oracle(fixture) == 3
    for i, row in enumerate(fixture):
        row.update({k: int(0 in row["hits"]) for k in FIELDS})
        row.update(
            project="a" if i % 2 else "b",
            search=int(i < 2),
            reviewed=int(i < 4),
            decision="preserve" if i % 2 else "revise",
        )
    x, projects = all_results(fixture)
    assert len(projects) == 2 and x["total"]["search"]["n"] == 2
    assert x["total"]["sensitive"]["opportunity"]["n"] == 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--grid", action="store_true")
    parser.add_argument("--write", action="store_true")
    a = parser.parse_args()
    if a.test:
        self_test()
    elif a.grid:
        print(frame_for()[1])
    else:
        main(a.write)
