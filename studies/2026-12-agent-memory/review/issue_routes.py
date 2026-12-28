"""Validate dates, selected BM25 scores, evidence and Git paths without a checkout."""

import argparse
import math
import re
from collections import Counter, defaultdict
from datetime import datetime

from distance import distance
from inspection import csv_text
from lineage import check
from path_review import key
from portfolios import MODES, P, emit, encode, read, read_all

BUILD = "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
TYPES = ("edit", "issue", "first", "matched")
POSITIVE = ("preserve", "revise")


def confirm(row, calendar, expected):
    assert row["query"] == expected["query"]
    assert row["project"] == calendar["project"] == expected["repo"]
    assert row["commit"] == calendar["commit"]
    assert row["written"] < row["at"] == int(datetime.fromisoformat(calendar["at"]).timestamp())
    stats = row["eligible"]
    assert all(v >= 0 for v in stats.values())
    assert (
        sum(
            stats.get(k, 0)
            for k in ("eligible", "extension", "nonregular", "large", "path", "encoding", "zero")
        )
        == stats["entries"]
    )
    n = stats["blocks"]
    assert len(row["cells"]) == min(3, row["matched_files"])
    assert len({c["path"] for c in row["cells"]}) == len(row["cells"])
    assert 0 <= row["matched_files"] <= row["matches"] <= n
    assert row["matched_files"] <= stats.get("eligible", 0)
    assert sorted(row["cells"], key=lambda r: (-r["score"], r["path"], r["start"])) == row["cells"]
    for s in row["cells"]:
        assert (s["start"] - 1) % 21 == 0 and 1 <= s["start"] <= s["end"] <= s["start"] + 20
        assert all(re.fullmatch("[0-9a-f]{64}", s[t]) for t in ("block", "sha"))
        assert 0 < len(s["hits"]) <= row["words"] and s["size"] <= stats["tokens"]
        assert sum(f for f, _ in s["hits"]) <= s["size"]
        smooth = 1.2 * (0.25 + 0.75 * s["size"] / (stats["tokens"] / n))
        assert all(tf >= 1 and 1 <= df <= n for tf, df in s["hits"])
        score = math.fsum(
            math.log1p((n - df + 0.5) / (df + 0.5)) * 2.2 * tf / (tf + smooth)
            for tf, df in s["hits"]
        )
        assert abs(s["score"] - score) < 1e-10 and score > 0


def validate(groups, visits, calendar, writers):
    source = read(P / "issue-locations.jsonl")
    expected = {r["id"]: r for r in read(P / "search.jsonl")}
    plan = {r["id"]: r for r in source}
    assert len(source) == len(plan) == len(visits) and set(plan) == set(visits)
    for k, item in plan.items():
        confirm(item, calendar[k], expected[k])
    result = {}
    trials = read(P / "issue-routes.jsonl")
    assert len(trials) == len(groups) == 51
    for record, group in zip(trials, groups):
        assert group["project"] == record["project"] and record["build"] == BUILD
        assert min(x["id"] for x in group["readers"]) == record["verified"]
        assert [(z["id"], z["slot"], z["trace"]) for z in record["writers"]] == [
            (z["id"], z["slot"], z["wider"]) for z in group["writers"]
        ]
        for trial in record["readers"]:
            k = trial["id"]
            assert k not in result and calendar[k]["project"] == record["project"]
            assert trial["rev"] == visits[k]["commit"]
            assert set(trial["status"]) == {
                s for s in calendar[k]["prior"] if writers[s]["wider"]["written"]
            }
            for rec in trial["status"].values():
                assert 0 <= rec["unresolved"] <= rec["total"] and 0 <= rec["drift"] <= rec["total"]
            assert len(trial["probes"]) == len(plan[k]["cells"])
            for probe in trial["probes"]:
                for via in MODES:
                    assert set(probe[via]) <= set(trial["status"])
                assert min(probe["chars"], probe["header"]) >= 0
            cells = []
            for w in trial["windows"]:
                cell = w["cell"]
                assert cell["end"] <= w["length"]
                cells.append({t: x for t, x in cell.items() if t != "git_ident"})
            assert cells == plan[k]["cells"]
            result[k] = trial
    assert set(result) == set(visits)
    return result, plan


def paths(r, ancestry, returns, n):
    visit = dict(commit=r["commit"], cells=[w["cell"] for w in ancestry["windows"][:n]])
    git = dict(rev=ancestry["rev"], windows=ancestry["windows"][:n])
    owners, recent, length = check(visit, git)
    probes = returns[:n]
    assert len(visit["cells"]) == len(probes)
    via = {k: {s for p in probes for s in p[k]} for k in MODES}
    via["either"] = via["lookup"] | via["read"]
    return dict(
        cells=visit["cells"],
        lines=length,
        chars=sum(p["chars"] for p in probes),
        warnings=sum(p["warning"] for p in probes),
        via=via,
        git=set(owners) | recent,
        five=set(owners[:5]),
        recent=recent,
        blame=set(owners),
    )


def selected():
    groups = read(P / "accumulation.jsonl")
    writers, visits, relationships, calendar = read_all(groups, True)
    ranked, plan = validate(groups, visits, calendar, writers)
    old = {r["id"]: r for r in read(P / "git-routes.jsonl")}
    ledgers = []
    seen = {}
    for k, r in sorted(visits.items()):
        d = ranked[k]
        chosen = dict(
            edit=paths(r, old[k], r["wider"]["probes"], 3),
            issue=paths(r, d, d["probes"], 3),
            first=paths(r, d, d["probes"], 1),
            matched=paths(r, d, d["probes"], len(r["cells"])),
        )
        assert chosen["edit"]["cells"] == r["cells"]
        seen[k] = chosen
        for group, v in chosen.items():
            ledgers.append(
                dict(
                    id=k,
                    project=calendar[k]["project"],
                    method=group,
                    reads=len(v["cells"]),
                    lines=v["lines"],
                    chars=v["chars"],
                    warnings=v["warnings"],
                    **{name: len(v[name]) for name in ("blame", "recent", "git", "five")},
                    **{name: len(z) for name, z in v["via"].items()},
                )
            )
    return writers, relationships, plan, ledgers, seen


def score(relations, writers, seen):
    annotations = {key(x): x for x in read(P / "inspection-pairs.csv") if x["calendar"] == "1"}
    single = {
        key(r)
        for r in read(P / "nomination-jobs.csv")
        if r["single_label"] in POSITIVE and r["in_schedule"] == "1"
    }
    citations = {key(x): x for x in read(P / "distance-citations.jsonl")}
    assert (len(annotations), len(single), len(citations)) == (1924, 19, 334)
    ids = {(e["id"], e["prior"]) for e in relations}
    assert set(annotations) | single | set(citations) <= ids
    assert Counter(
        r["assessment"] for r in annotations.values() if r["assessment"] in POSITIVE
    ) == dict(preserve=347, revise=64)
    for row in relations:
        k, j, s = row["id"], row["prior"], row["slot"]
        pair = k, j
        x = annotations.get(pair, {})
        meta = dict(
            id=k,
            earlier=j,
            project=row["project"],
            label=x.get("assessment", "unknown"),
            support=x.get("support", ""),
            single=int(pair in single),
            marked=int(row["target"]),
            search=int(row["search"]),
            cited=int(row["ref"]),
        )
        assert (meta["support"] == "code" and meta["label"] in POSITIVE) == (pair in citations)
        for name in TYPES:
            loc = seen[k][name]
            rev = writers[s]["commit"]
            routes = loc["via"]
            if name == "edit":
                assert all(row["wider"][v] == (s in routes[v]) for v in MODES)
            refs = citations.get(pair, {}).get("citations", [])
            for entry in refs:
                assert all(
                    entry["sha"] == c["sha"] for c in loc["cells"] if c["path"] == entry["path"]
                )
            visible = [distance(loc["cells"], c["path"], c["line"])[1] == 0 for c in refs]
            baseline = bool(row["search"] or row["ref"])
            all_history = baseline or rev in loc["git"]
            yield dict(
                **meta,
                method=name,
                cited_lines=len(refs),
                returned_lines=sum(visible),
                any_line=int(any(visible)),
                all_lines=int(bool(refs) and all(visible)),
                discussions=int(baseline),
                blame=int(rev in loc["blame"]),
                recent=int(rev in loc["recent"]),
                plus_five=int(baseline or rev in loc["five"]),
                history=int(all_history),
                **{via: int(s in credited) for via, credited in routes.items()},
            )


def metrics(table):
    def count(group):
        return dict(
            pairs=len(group),
            jobs=len({r["id"] for r in group}),
            projects=len({r["project"] for r in group}),
        )

    summary = dict(total=count(table))
    for col in (
        "read",
        "lookup",
        "full",
        "startup",
        "either",
        "any_line",
        "all_lines",
        "search",
        "discussions",
        "blame",
        "recent",
        "plus_five",
        "history",
    ):
        summary[col] = count([r for r in table if r[col]])
    for policy in ("discussions", "plus_five", "history", "combined"):

        def prior(x):
            return x[policy] if policy != "combined" else x["history"] or x["any_line"]

        covered = {r["id"] for r in table if prior(r)}
        for v in ("read", "lookup", "either", "full"):
            new = [x for x in table if not prior(x) and x[v]]
            extra = {x["id"] for x in new}
            summary[v + "_beyond_" + policy] = dict(
                **count(new), new_jobs=len(extra - covered), union_jobs=len(covered | extra)
            )
    return summary


def analysis(pairs, jobs, plan):
    by = defaultdict(list)
    for r in pairs:
        by[r["method"]].append(r)
    totals = Counter()
    for x in plan.values():
        totals.update(x["eligible"])
    answer = dict(n=len(plan), indexed=dict(totals), by={})
    for t in TYPES:
        records = [j for j in jobs if j["method"] == t]
        assert len(records) == 952 and len(by[t]) == 19398
        work = {
            k: sum(r[k] for r in records)
            for k in records[0]
            if k not in {"id", "method", "project"}
        }
        for channel in (*MODES, "either"):
            assert work[channel] == sum(r[channel] for r in by[t])
        arm = dict(work=work)
        answer["by"][t] = arm
        values = by[t]
        arm["all"] = metrics(values)
        for label in (
            "unreviewed",
            "reviewed",
            "decision",
            "single",
            "marked",
            "code",
            "preserve",
            "revise",
        ):

            def applies(r):
                if label == "unreviewed":
                    return r["label"] == "unknown"
                if label == "reviewed":
                    return r["label"] != "unknown"
                if label == "decision":
                    return r["label"] in POSITIVE
                if label in ("marked", "single"):
                    return r[label]
                if label == "code":
                    return r["cited_lines"]
                return r["label"] == label

            arm[label] = metrics([x for x in values if applies(x)])
    return answer


def main(write):
    writers, relations, plan, jobs, seen = selected()
    pairs = list(score(relations, writers, seen))
    report = analysis(pairs, jobs, plan)
    original = report["by"]["edit"]["code"]
    assert (original["any_line"]["pairs"], original["all_lines"]["pairs"]) == (69, 43)
    emit(P / "issue-jobs.csv", csv_text(jobs), write)
    emit(P / "issue-pairs.csv", csv_text(pairs), write)
    emit(P / "issue-results.json", encode(report), write)
    for name, r in report["by"].items():
        coverage = r["code"]
        print(name, r["work"]["reads"], "reads", coverage["any_line"], "direct")
        print("Extra pointers", coverage["either_beyond_combined"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
