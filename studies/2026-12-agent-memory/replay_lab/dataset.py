"""Account for every assignment and distinguish published, rewound and repeated controls."""

import csv
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from .opening import table
from .search import measure, report
from .session import iso
from .stream import summarize
from .timeline import dated, load


def rows(raw, name):
    return list(map(json.loads, (raw / (name + ".jsonl")).read_text().splitlines()))


def group(raw, name):
    return [
        r
        for p in sorted((raw / name).glob("*.jsonl"))
        for r in map(json.loads, p.read_text().splitlines())
    ]


def index(entries, keys=None):
    entries = list(entries)
    out = {r["id"]: r for r in entries}
    if len(out) != len(entries) or (keys is not None and out.keys() != set(keys)):
        raise ValueError("Duplicated, missing or unexpected assignment")
    return out


def sheet(records):
    f = io.StringIO(newline="")
    writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    for row in records:
        if any(str(x).startswith(("=", "+", "-", "@", "\t", "\r")) for x in row.values()):
            raise ValueError("Spreadsheet formula in data")
        writer.writerow(row)
    return f.getvalue()


def check_search(raw, prefix, audits):
    leads = index(rows(raw, prefix + "leads"), audits)
    rankings = index(rows(raw, prefix + "rankings"), leads)
    scores = index(rows(raw, prefix + "query-hits"), leads)
    for k, r in rankings.items():
        if (
            scores[k] != measure(r, leads[k], audits[k])
            or leads[k]["prior"] != audits[k]["requests"]
            or k in r["bm25"]
        ):
            raise ValueError("Inconsistent search result")
    summary = report(list(scores.values()))
    if summary != json.loads((raw / (prefix + "search.json")).read_text()):
        raise ValueError("Search summary changed")
    return leads, scores, summary


def status(values):
    return Counter(t["status"] for t in values)


def success(r):
    return r.get("status") == "reproduced"


def controls(raw, by, cuts):
    first, extra, retry = map(lambda d: group(raw, d), ("controls", "fresh", "recovery"))
    primary = index(first + extra)
    if not primary.keys() <= by.keys():
        raise ValueError("Control outside the landing table")
    diagnostics = {r["id"] for r in retry if success(r)} | {
        r["id"] for r in extra if success(r.get("diagnostic", {}))
    }
    if not diagnostics <= primary.keys() or any(success(primary[k]) for k in diagnostics):
        raise ValueError("Inconsistent secondary controls")
    dated_checks = {k: r for k, r in primary.items() if k in cuts}
    moved = index(rows(raw, "recheck"), {k for k in dated_checks if cuts[k]["state"] == "rewound"})
    strict = {k: moved.get(k, r) for k, r in dated_checks.items() if "audit" in cuts[k]}
    repeated = index(
        rows(raw, "repeat"),
        {k for k, r in strict.items() if r["status"] in ("reproduced", "no_exact_flip")},
    )
    for r in [*moved.values(), *repeated.values()]:
        k = r["id"]
        if r["base"] != cuts[k]["base"] or r["python"] != primary[k]["python"]:
            raise ValueError("Tried to transfer a grade across checkouts")
    stable = {k for k, r in repeated.items() if success(r) and success(strict[k])}
    summary = dict(
        initial=status(first),
        additional=status(extra),
        attempts=status(primary.values()),
        secondary=len(diagnostics),
        dated=status(dated_checks.values()),
        dated_secondary=len(diagnostics & cuts.keys()),
        retested=status(moved.values()),
        lost_on_move=sum(success(primary[k]) and not success(r) for k, r in moved.items()),
        opening=status(strict.values()),
        repeat=status(repeated.values()),
        twice=len(stable),
        gained_on_repeat=sum(success(r) and k not in stable for k, r in repeated.items()),
        lost_on_repeat=sum(not success(r) and success(strict[k]) for k, r in repeated.items()),
    )
    return primary, diagnostics, strict, repeated, stable, summary


def relations(k, a, lead):
    sources = defaultdict(list)
    for w in lead["witnesses"]:
        sources[w["previous"]].append(w)
    causes = defaultdict(list)
    for c in lead["chains"]:
        causes[c["b"]].append(c["a"])
    for source in sorted(set(sources) | set(a["early_refs"]) | set(a["later_refs"])):
        yield dict(
            reader=k,
            earlier=source,
            lines=len(sources[source]),
            chains_from="|".join(sorted(causes[source])),
            issue_reference=int(source in a["prompt_refs"]),
            before_reference=int(source in a["early_refs"]),
            later_only=int(source in a["later_refs"]),
            cross_file=int(source in a["cross"]),
        )


def writer_coverage(pairs, readers, writers, rankings, stable):
    """A public precedent is not necessarily in the stream of actual writer assignments."""

    def available(session, k):
        return (
            session
            and session["tree"] == "checked"
            and k in writers
            and writers[k]["slot"] in session["prior"]
        )

    for row in pairs:
        k, prev = row["reader"], row["earlier"]
        can_write = bool(available(readers.get(k), prev))
        row["writer_available"] = int(can_write)
        row["writer_chain"] = int(
            can_write and any(available(writers[prev], a) for a in row["chains_from"].split("|") if a)
        )
        row["writer_rank"] = rankings[k]["bm25"].index(prev) + 1 if can_write and row["lines"] else None

    def one(subset):
        linked = {p["reader"] for p in subset if p["writer_rank"]}
        chains = {p["reader"] for p in subset if p["writer_chain"]}
        return dict(
            linked=len(linked),
            projects=len({readers[k]["project"] for k in linked}),
            top_five=len({p["reader"] for p in subset if p["writer_rank"] and p["writer_rank"] <= 5}),
            short_archives=sum(readers[k]["archive"] < 20 for k in linked),
            chained=len(chains),
            chain_projects=len({readers[k]["project"] for k in chains}),
        )

    return dict(all=one(pairs), controlled=one([p for p in pairs if p["reader"] in stable]))


def aggregate(cohort):
    def count(key):
        return sum(bool(t[key]) for t in cohort)

    return dict(
        tasks=len(cohort),
        projects=len({t["project"] for t in cohort}),
        languages=Counter(t["language"] for t in cohort),
        partitions=Counter(t["partition"] for t in cohort),
        statuses=Counter(t["opening_status"] for t in cohort),
        reviewable=count("reviewable"),
        prior=count("prior_requests"),
        archive=count("worklog"),
        six_months=count("six_months"),
        tokens_median=median(t["tokens"] for t in cohort) if cohort else None,
        above_128k=sum(t["tokens"] > 131072 for t in cohort),
        above_256k=sum(t["tokens"] > 262144 for t in cohort),
        attempted=count("opening_control"),
        first=sum(t["opening_control"] == "reproduced" for t in cohort),
        twice=count("twice"),
        twice_line=sum(t["twice"] and bool(t["line_changes"]) for t in cohort),
        twice_chain=sum(t["twice"] and bool(t["chains"]) for t in cohort),
        files=count("same_file"),
        lines=count("line_changes"),
        chained=count("chains"),
        chains=sum(t["chains"] for t in cohort),
        cross_file=count("cross_file"),
        explicit=count("prompt_refs"),
        older_work=sum(t["prior_requests"] for t in cohort),
        prior_trace=count("prior_trace"),
    )


def assemble(raw):
    records = load(raw)
    by = index(records)
    dated_rows = index(dated(records))
    cuts = table(raw)
    if cuts.keys() != dated_rows.keys():
        raise ValueError("Invalid cutoffs")
    audits = index(rows(raw, "archive-audit"), cuts)
    adjusted = {k: r["audit"] for k, r in cuts.items() if "audit" in r}
    validation = index(rows(raw, "validation"), cuts)
    exports = rows(raw, "exports")
    original, query, initial_result = check_search(raw, "", audits)
    leads, rank, strict_result = check_search(raw, "opening-", adjusted)
    primary, diagnostics, strict, repeated, stable, grades = controls(raw, by, cuts)
    events = rows(raw, "stream")
    stream = summarize(events)
    if stream != json.loads((raw / "stream.json").read_text()):
        raise ValueError("Invalid event summary")
    readers = index(e for e in events if e["role"] == "reader")
    writers = index(e for e in events if e["role"] == "writer")
    items = []
    pairs = []
    for k, t in dated_rows.items():
        cut = cuts[k]
        a = adjusted.get(k, {})
        old = audits[k]
        lead = leads.get(k, {})
        q = rank.get(k, {})
        v = validation[k]
        position = v.get("rank", 0)
        if bool(0 < position <= 1000) != (k in readers):
            raise ValueError("Different review sample")
        if k in readers and (
            readers[k]["documents"] != a["document_hash"] or readers[k]["tree"] != v["tree"]
        ):
            raise ValueError("Mismatched session")
        if k in leads:
            pairs.extend(relations(k, a, lead))
        row = dict(
            id=k,
            project=t["canonical"],
            language=t["language"],
            partition=old["partition"],
            screen_rank=position or "",
            in_queue=int(k in readers),
            reader_slot=readers.get(k, {}).get("slot", ""),
            writer_slot=writers.get(k, {}).get("slot", ""),
            eligible_writers=len(readers[k]["prior"]) if k in readers else "",
            issue=t["issue"],
            issue_created=iso(t["issue_created"]),
            pr=t["pr"],
            opened=iso(t["created"]),
            integrated=iso(t["available"]),
            published_base=t["base"],
            landing=t["landing"],
            opening_status=cut["state"],
            opening_base=cut["base"] if a else "",
            tree=v["tree"],
            partial=int(t["partial"]),
            reviewable=int(v["tree"] == "checked" and not t["partial"]),
            document_hash=a.get("document_hash", ""),
            worklog=a.get("archive_tasks", 0),
            prior_requests=a.get("requests", 0),
            prior_trace=a.get("prior_traces", 0),
            six_months=lead.get("half_year", 0),
            tokens=a.get("worklog_tokens", 0),
            files=a.get("files", 0),
            same_file=len(lead.get("same_file", [])),
            line_changes=q.get("targets", 0),
            chains=len(lead.get("chains", [])),
            cross_file=len(a.get("cross", [])),
            prompt_refs=len(a.get("prompt_refs", [])),
            bm25=q.get("bm25"),
            recent=q.get("recent"),
            published_lines=query[k]["targets"],
            published_bm25=query[k]["bm25"],
            published_control=primary.get(k, {}).get("status", ""),
            diagnostic=int(k in diagnostics),
            opening_control=strict.get(k, {}).get("status", ""),
            repeat_control=repeated.get(k, {}).get("status", ""),
            twice=int(k in stable),
        )
        items.append(row)
    items.sort(key=lambda r: (r["project"], r["opened"], r["id"]))
    earlier = [r for r in items if r["opening_base"]]
    desk = [r for r in items if r["in_queue"]]
    ready = [r for r in items if r["reviewable"]]
    if (
        len(desk) != 1000
        or len(exports) != len({r["project"] for r in ready})
        or {e["repo"] for e in exports} != {by[r["id"]]["repo"] for r in ready}
        or any(cuts[e["id"]]["base"] != e["base"] or e["objects"] <= 0 for e in exports)
    ):
        raise ValueError("Incomplete queue or export checks")
    inventory = json.loads((raw / "inventory.json").read_text())
    found = group(raw, "landings")
    if {r["id"] for r in found if r["status"] == "verified"} != by.keys():
        raise ValueError("Inconsistent landing set")
    mirrors = json.loads((Path(__file__).parent / "mirrors.json").read_text())
    chosen = {k.lower() for k in mirrors}
    trace = rows(raw, "trajectory-receipts")
    writer_stats = writer_coverage(
        pairs, readers, writers, index(rows(raw, "opening-rankings"), adjusted), stable
    )
    summary = dict(
        inventory=inventory,
        mirrors=len(chosen),
        candidates=sum(t["repo"] in chosen for t in rows(raw, "catalog")),
        trajectories={
            k: sum(r.get(k, 0) for r in trace)
            for k in ("prompt_found", "possible_label", "submitted", "identical", "tool_results")
        },
        landing=status(found),
        projects=len({r["repo"] for r in records}),
        extra_files=sum(r["other_files"] > 0 for r in records),
        request=Counter(r["request_status"] for r in records),
        titles_restored=sum(r["restored"] for r in dated_rows.values()),
        confirmed=sum("pr" in r for r in records),
        dated=len(items),
        dated_projects=len({r["project"] for r in items}),
        dated_languages=len({r["language"] for r in items}),
        range=[min(r["opened"] for r in items), max(r["opened"] for r in items)],
        cuts=Counter(r["opening_status"] for r in items),
        trees=Counter(r["tree"] for r in items),
        original_leads={
            k: sum(bool(r[k]) for r in original.values())
            for k in ("prior", "same_file", "witnesses", "chains")
        },
        exclusions={k: sum(r[k] for r in audits.values()) for k in ("lower", "ineligible", "after_base")},
        exports=len(exports),
        controls=grades,
        search=initial_result,
        opening_search=strict_result,
        stream=stream,
        writer_coverage=writer_stats,
        opening=aggregate(earlier),
        reviewable=aggregate(ready),
        queue=aggregate(desk),
        screen=aggregate([r for r in ready if r["partition"] == "screen"]),
        controlled=aggregate([r for r in ready if r["twice"]]),
        handoff=json.loads((raw / "handoff.json").read_text()),
        company=json.loads((raw / "company.json").read_text()),
    )
    return summary, items, pairs, events
