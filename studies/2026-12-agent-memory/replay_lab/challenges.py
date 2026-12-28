"""Build an evaluator-only inventory of delayed regression risks. Keep all 59 assignments intact."""

import argparse
import ast
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from field_lab.history import git

from .catalog import catalog
from .consequences import inventory, passed_both, reproducible
from .dataset import index, rows, sheet
from .exercise import inputs, predecessors
from .opening import adjust, table
from .replicate import confirm, scheduled, signature
from .search import retrieve
from .session import archive, at_assignment, fingerprint
from .sources import HERE, RAW, repositories


def validated(tasks, hits, reruns):
    """Recalculate every repeated verdict, including any additional published failures."""
    controls = index(reruns, hits)
    verified = []
    for key, group in hits.items():
        record = controls[key]
        need = set(tasks[key]["FAIL_TO_PASS"])
        keep = set(tasks[key]["PASS_TO_PASS"])
        labels = need | keep | {s for p, _ in group for s in p["lost"]}
        tests = {signature(r): r for r in record["variants"]}
        if len(tests) != len(record["variants"]) or len(tests) != len(group):
            raise ValueError("Wrong number of repeated variants")
        for p, _ in group:
            r = tests[signature(p)]
            state, failed = confirm(
                need, labels, record["before"], record["fixed"], r["broken"], set(p["lost"])
            )
            if r["lost"] != p["lost"] or r["state"] != state or r["failed"] != failed:
                raise ValueError("Incorrect claim of an earlier failure")
            if state == "replicated":
                verified.append(dict(p, published_failed=len(keep.intersection(failed))))
    return verified


def definitions(source):
    """Compare dated top-level tests. The same pytest name can cover a different expectation."""
    by_name = defaultdict(list)
    for f in ast.parse(source).body:
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            by_name[f.name].append(ast.dump(f))
    return {k: v[0] for k, v in by_name.items() if len(v) == 1}


def contrast(control, after, before):
    if control != ["passed"] * 2 or after != ["failed"] * 2 or len(before) != 2 or before[0] != before[1]:
        return "unresolved"
    return {"failed": "fails_either_version", "passed": "only_strengthened_test"}.get(
        before[0], "unresolved"
    )


def attribute(results, jobs, tasks, verified):
    checks = {signature(p): p["lost"] for p in verified}
    unique = set()
    output = []
    for r in results:
        k, w, test = r["reader"], r["earlier"], r["test"]
        key = signature(r)
        state = contrast(r["control"], r["after"], r["before"])
        if (
            (key, w, test) in unique
            or w not in predecessors(jobs[k])
            or test not in tasks[w]["FAIL_TO_PASS"]
            or test not in checks.get(key, [])
            or state != r["state"]
        ):
            raise ValueError("Invalid earlier test contrast")
        unique.add((key, w, test))
        output.append(dict(earlier=w, reader=k, path=r["path"], line=r["first"], test=test, state=state))
    return output


@lru_cache(maxsize=80)
def functions(repo, rev, path):
    return definitions(git(repo, "show", rev + ":" + path))


def unchanged(repo, earlier, checkout, selector):
    path, node = selector.split("::", 1)
    name = node.partition("[")[0]
    old = functions(repo, earlier, path).get(name)
    return old is not None and old == functions(repo, checkout, path).get(name)


def rankings(raw, jobs, history, readers):
    cuts = table(raw)
    by_repo = defaultdict(list)
    for t in history.values():
        by_repo[t["repo"]].append(t)
    for repo, group in by_repo.items():
        keys = [t["id"] for t in group if t["id"] in readers]
        if not keys:
            continue
        docs = json.loads((raw / "events" / (repo.replace("/", "__") + ".json")).read_bytes())
        for k in keys:
            target = at_assignment(adjust(history[k], cuts[k]))
            files, _ = archive(group, docs, target)
            if target["base"] != jobs[k]["checkout"] or fingerprint(files) != jobs[k]["documents"]:
                raise ValueError("Ranking a different archive")
            ranked = retrieve(target, group, docs)["bm25"]
            if len(ranked) != int(jobs[k]["prior_documents"]) or not set(predecessors(jobs[k])) <= set(
                ranked
            ):
                raise ValueError("Missing dated handoff")
            yield k, ranked


def screen(jobs, tasks, traces, blocks):
    counts = Counter(jobs=len(jobs))
    failures, pairs = [], []
    for k, job in jobs.items():
        if not predecessors(job):
            continue
        counts["later_jobs"] += 1
        rec = json.loads((traces / (k + ".json")).read_bytes())
        current = set(tasks[k]["FAIL_TO_PASS"])
        if not reproducible(rec, current):
            failures.append(k)
        gap = {s for b in blocks if b["reader"] == k for s in b["tests"]}
        for w in predecessors(job):
            counts["possible_pairs"] += 1
            old = set(tasks[w]["FAIL_TO_PASS"])
            if old.intersection(tasks[k]["PASS_TO_PASS"]):
                counts["listed_pairs"] += 1
            both = passed_both(rec, old)
            if both:
                counts["some_old_check_passed_both"] += 1
            if both == old:
                counts["all_old_checks_passed_both"] += 1
            if k in failures:
                continue
            counts["pairs_with_reproduced_target"] += 1
            if both & gap:
                pairs.append((w, k, "coverage", both & gap))
            if both & current:
                pairs.append((w, k, "reused_name", both & current))
    return dict(counts, target_exclusions=failures), pairs


def connection(prior, job, kind, checks, old, probes, verified, ranked, tasks, history, repo):
    w, k = prior["id"], job["id"]

    def matches(p):
        return p["reader"] == k and bool(checks.intersection(p["tests"]))

    losses = [p for p in verified if matches(p) and checks.intersection(p["lost"])]
    lost = {s for p in losses for s in p["lost"] if s in checks}
    identical = {s for s in lost if unchanged(repo, history[w]["landing"], job["checkout"], s)}
    shared = {s for s in lost if any(s in tasks[i]["FAIL_TO_PASS"] for i in predecessors(job) if i != w)}
    days = (datetime.fromisoformat(job["opened"]) - datetime.fromisoformat(prior["integrated"])).days
    if days < 0 or w not in predecessors(job):
        raise ValueError("No earlier work")
    return dict(
        earlier=w,
        reader=k,
        kind=kind,
        between=int(job["step"]) - int(prior["step"]) - 1,
        days=days,
        issue_rank=ranked.index(w) + 1,
        documents=len(ranked),
        published=len(checks.intersection(tasks[k]["PASS_TO_PASS"])),
        checks=len(checks),
        blocks=sum(map(matches, old)),
        branches=sum(map(matches, probes)),
        replicated=len(losses),
        outside_published=sum(not p["published_failed"] for p in losses),
        exact_unshared=len(identical - shared),
        modified=len(lost - identical),
        shared=len(shared),
        lost="|".join(sorted(lost)),
    )


def assemble(raw, receipts):
    jobs, tasks, history = inputs(raw)
    repos = {n: path for n, path, _ in repositories(raw)}
    traces = receipts / "impact"
    old = [dict(p, mode="block") for p in rows(receipts, "losses")]
    probes = rows(receipts, "branch")
    scheduled(old, inventory(jobs, tasks, history, traces, repos, False))
    hits = scheduled(probes, inventory(jobs, tasks, history, traces, repos, True))
    verified = validated(tasks, hits, rows(receipts, "verified"))
    attributions = attribute(rows(receipts, "isolate"), jobs, tasks, verified)
    stats, pairs = screen(jobs, tasks, traces, old)
    ranks = dict(rankings(raw, jobs, history, {k for w, k, kind, checks in pairs}))
    links = [
        connection(
            jobs[w],
            jobs[k],
            kind,
            checks,
            old,
            probes,
            verified,
            ranks[k],
            tasks,
            history,
            repos[history[k]["repo"]],
        )
        for w, k, kind, checks in pairs
    ]
    reached = [r for r in links if r["kind"] == "coverage"]
    stats.update(
        coverage_pairs=len(reached),
        coverage_jobs=len({r["reader"] for r in reached}),
        repeated_name_pairs=len(links) - len(reached),
        block_trials=dict(Counter(p["state"] for p in old)),
        branch_trials=dict(Counter(p["state"] for p in probes)),
        branch_jobs=len({p["reader"] for p in probes}),
        replicated_variants=len(verified),
        replicated_jobs=len({p["reader"] for p in verified}),
        replicated_pairs=sum(r["replicated"] > 0 for r in reached),
        unshared_unchanged_pairs=sum(r["exact_unshared"] > 0 for r in reached),
        published_green_jobs=sorted({p["reader"] for p in verified if not p["published_failed"]}),
        changed_expectations=dict(Counter(a["state"] for a in attributions)),
    )
    variants = [
        dict(
            reader=p["reader"],
            path=p["path"],
            line=p["first"],
            operation=p["mode"],
            published_failed=p["published_failed"],
            lost="|".join(p["lost"]),
            errors="|".join(p["failures"][s] for s in p["lost"]),
        )
        for p in verified
    ]
    return stats, links, variants, attributions


def transfer(raw, folder):
    with (folder / "replay.csv").open() as f:
        pool = [r for r in csv.DictReader(f) if r["in_queue"] == "1" and r["reviewable"] == "1"]
    records = catalog(raw)
    return [
        {k: r[k] for k in ("id", "project", "issue", "eligible_writers", "twice")}
        for r in pool
        if "vibe" in records[r["id"]]["sources"]
    ]


def build(raw, receipts, folder, verify):
    stats, links, variants, attributions = assemble(raw, receipts)
    external = transfer(raw, folder)
    stats.update(
        vibe_overlap=len(external), vibe_overlap_repeated=sum(r["twice"] == "1" for r in external)
    )
    for name, body in {
        "challenges.csv": sheet(links),
        "variants.csv": sheet(variants),
        "expectations.csv": sheet(attributions),
        "transfer.csv": sheet(external),
        "challenges.json": json.dumps(stats, indent=2, sort_keys=True) + "\n",
    }.items():
        path = folder / ("replay-" + name)
        if verify:
            if path.read_bytes() != body.encode():
                raise ValueError("Different report: " + name)
        else:
            path.write_text(body)
    print(json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--raw", type=Path, default=RAW)
    cli.add_argument("--receipts", type=Path, default=RAW.parent / "replay-exercise-v1")
    cli.add_argument("--verify", action="store_true")
    a = cli.parse_args()
    build(a.raw.resolve(), a.receipts.resolve(), HERE.parent / "results", a.verify)
