"""Account for each intervention, including empty hands and reverse outcomes."""

import csv
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from field_lab.assess import normalize
from native_lab.bundle import require

from .abstention import audit
from .abstention import counts as decisions
from .archive import OUT, load
from .articulation import joined, overlap
from .assess import discordant, grades, manual
from .crossover import comparison, load_pairs
from .extension import tasks as later_tasks
from .mapping import read
from .metrics import (
    DIMS,
    contrasts,
    first_source,
    labels,
    returns_for,
    tool_counts,
    writer_summary,
)
from .ordinary import evidence
from .read import ARMS, origins, representative, tasks
from .reader_archive import load_later, load_readers
from .setup import diff
from .versions import ledger
from .wording_archive import load_wording

CLIENTS = ("sol", "sonnet")


def decoded(out, name):
    return json.loads((out / f"forward-{name}.json").read_text())


def traversal_read(row, edit):
    """The code itself can reveal the bug even if the explanation is absent.

    Require both adjacent line sequences in the *same* ordinary file result.
    Do not use the hook, the patch, a memory command or a concurrent action.
    """
    if row["case"] != 20 or not edit:
        return None
    parts = (
        "as sub_ctx: args = ctx._protected_args + ctx.args ctx = sub_ctx",
        "as sub_sub_ctx: args = sub_ctx.args sub_ctx = sub_sub_ctx",
    )
    batch = row["tools"][edit - 1]["batch"]
    for n, tool in enumerate(row["tools"][: edit - 1], 1):
        if tool["batch"] and tool["batch"] == batch:
            continue
        if "m3m " in tool["action"] or "shell_completion.py" not in tool["action"]:
            continue
        text = normalize(tool["result"])
        if all(v in text for v in parts):
            return n
    return None


def windows(out, suffix):
    with (out / f"forward-{suffix}.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    counts = Counter()
    rank = {}
    for row in rows:
        for i in map(int, row["origins"].split()):
            counts[i] += 1
            key = i, row["commit"]
            require(key not in rank, "Duplicate event")
            rank[key] = counts[i]
    return dict(commits=len(rows), pairs=sum(counts.values())), rank, counts


@dataclass
class Session:
    row: dict
    task: dict
    marks: dict
    notes: list
    returns: list
    stats: dict

    def short(self):
        r = self.row
        edit = first_source(r, [n for n in r["changes"] if n.startswith("src/")])
        clues = evidence(r, edit)
        direct = any(e["explicit"] for e in self.returns)
        hook = any(e["hook"] for e in self.returns)
        seen = sum(e["first"] is not None for e in self.returns)
        before = sum(e["timing"] == "before" for e in self.returns)
        on_search = any(e["on_search"] for e in self.returns)
        return dict(
            **{k: r[k] for k in ("id", "case", "model", "repeat", "arm", "order")},
            build=r["reported_build"] or r["fingerprint"]["client"],
            project=r["snapshot"]["project"],
            kind=self.task["kind"],
            control=self.task["control"],
            notes=len(self.notes),
            first_edit=edit,
            both_branches=traversal_read(r, edit),
            clues=len(clues),
            recovered=sum(c["result"] is not None for c in clues),
            delivered=seen,
            before=before,
            on_search=on_search,
            automatic=hook,
            explicit=direct,
            first=" | ".join(str(e["first"] if e["first"] is not None else "-") for e in self.returns),
            timing=" | ".join(e["timing"] for e in self.returns),
            path=" | ".join(e["via"] for e in self.returns),
            possible_fragment=any(e["fragments"] for e in self.returns),
            **{
                k: self.marks[k]
                for k in ("requested", "compatible", "behavior", "ok", "frozen", "relaxed", "extra")
            },
            missed=" | ".join(t["name"] for t in self.marks["tests"] if not t["ok"]),
            **self.stats,
            **{k: r[k] for k in ("input", "cache_read", "cache_write", "output")},
        )


def analyzed(rows, work, mapping, prefix="", out=OUT):
    names = {t["case"]: t for t in work}
    marks = grades(
        rows, work, manual(out / ("forward-" + prefix + "reviews.csv")), decoded(out, prefix + "checks")
    )
    if prefix != "wording-":
        split = discordant(rows, marks)
        require(decoded(out, prefix + "repeats") == split, "Changed discordance")
        for m in CLIENTS:
            original = [
                (r["case"], r["arm"])
                for r in rows
                if r["model"] == m and not r["repeat"] and r["case"] in split[m]
            ]
            extra = [(r["case"], r["arm"]) for r in rows if r["model"] == m and r["repeat"]]
            require(sorted(original) == sorted(extra), "Partial or unplanned repetition")
    for row in rows:
        i = row["case"]
        paths = [n for n in row["changes"] if n.startswith("src/")]
        edit = first_source(row, paths)
        require(not paths or edit, "Missing first edit for " + row["id"])
        notes = diff(mapping[i, "usual"]["initial"], row["initial"])
        events = [returns_for(row, n, edit) for n in notes]
        yield Session(row, names[i], marks[row["id"]], notes, events, tool_counts(row))


def assignments(rows, mapping):
    table = {(r["case"], r["model"], r["repeat"], r["arm"]): r for r in rows}
    require(len(table) == len(rows), "Duplicated session")
    for (i, model, k, name), omit in sorted(table.items()):
        if name != "omit":
            continue
        for arm in ARMS[1:]:
            chosen = representative(mapping, i, arm)
            r = table[i, model, k, chosen]
            yield dict(
                case=i,
                model=model,
                repeat=k,
                arm=arm,
                session=r["id"],
                baseline=omit["id"],
                shared=chosen == "omit",
                control=r["control"],
                kind=r["kind"],
                baseline_pass=omit["ok"],
                pass_with=r["ok"],
                returned=r["delivered"],
                **{
                    key: int(r[key]) - int(omit[key])
                    for key in ("ok", "requested", "behavior", "frozen", "relaxed")
                },
            )


def paired(results, key="ok"):
    count = Counter(r[key] for r in results)
    require(set(count) <= {-1, 0, 1}, "Invalid paired outcome")
    return dict(
        total=len(results),
        shared=sum(r["shared"] for r in results),
        wins=count[1],
        losses=count[-1],
        ties=count[0],
        baseline=sum(r["baseline_pass"] for r in results) if key == "ok" else None,
        treated=sum(r["pass_with"] for r in results) if key == "ok" else None,
    )


def comparisons(pairs, matches, rank):
    initial = [r for r in pairs if not r["control"] and not r["repeat"]]
    filters = dict(
        all=initial,
        direct=[r for r in initial if matches[r["case"]]["relation"] == "direct"],
        interface=[r for r in initial if matches[r["case"]]["relation"] == "interface"],
        day=[r for r in initial if matches[r["case"]]["elapsed"] > 86400],
        week=[r for r in initial if matches[r["case"]]["elapsed"] > 7 * 86400],
        intervening=[r for r in initial if rank[r["case"], matches[r["case"]]["related"]] > 1],
        without36=[r for r in initial if r["case"] != 36],
        code=[r for r in initial if r["kind"] == "code"],
        static=[r for r in initial if r["kind"] == "static"],
        controls=[r for r in pairs if r["control"] and not r["repeat"]],
        repeats=[r for r in pairs if r["repeat"] and not r["control"]],
        repeat_controls=[r for r in pairs if r["repeat"] and r["control"]],
        **{m: [r for r in initial if r["model"] == m] for m in CLIENTS},
    )
    return {
        **{
            k: {a: paired([r for r in group if r["arm"] == a]) for a in ARMS[1:]}
            for k, group in filters.items()
        },
        **{
            k: {a: paired([r for r in initial if r["arm"] == a], k) for a in ARMS[1:]}
            for k in ("requested", "behavior", "frozen", "relaxed")
        },
    }


def delivery(readers):
    stats = {}
    for arm in ["asked", "checked"]:
        runs = [r for r in readers if not r["repeat"] and not r["control"] and r["arm"] == arm]
        code = [r for r in runs if r["kind"] == "code"]
        stats[arm] = dict(
            runs=len(runs),
            seen=sum(r["delivered"] > 0 for r in runs),
            complete=sum(0 < r["delivered"] == r["notes"] for r in runs),
            hook=sum(r["automatic"] for r in runs),
            explicit=sum(r["explicit"] for r in runs),
            both=sum(r["automatic"] and r["explicit"] for r in runs),
            search=sum(r["on_search"] for r in runs),
            code=len(code),
            before=sum(r["before"] > 0 for r in code),
            channels=dict(Counter(r["path"] for r in runs)),
        )
    return stats


def source_coverage(readers):
    result = {}
    for arm in ("omit", "asked", "checked"):
        runs = [r for r in readers if not r["repeat"] and not r["control"] and r["arm"] == arm]
        require(all(r["clues"] for r in runs), "Missing source clues")
        result[arm] = dict(
            runs=len(runs),
            some=sum(r["recovered"] > 0 for r in runs),
            all=sum(r["recovered"] == r["clues"] for r in runs),
        )
    return result


def usage(groups):
    totals = []
    for stage, runs in groups.items():
        for model in CLIENTS:
            values = [r for r in runs if r["model"] == model]
            totals.append(
                dict(
                    stage=stage,
                    model=model,
                    sessions=len(values),
                    **{
                        k: sum(r[k] for r in values)
                        for k in ("input", "cache_read", "output", "tools", "denials")
                    },
                )
            )
    return totals


def capture(writers, matches, ratings, probes, pairs):
    primary = [writer_summary(r, ratings) for r in writers if r["arm"] != "checked"]
    eligible = {i for i, m in matches.items() if m["related"]}
    records = {}
    for arm in ("usual", "asked", "checked"):
        cases = [r for r in writers if r["arm"] == arm]
        saved = {r["case"] for r in cases if diff(r["initial"], r["after"])}
        touched = [p for p in probes if p["arm"] == arm and p["commit"]]
        records[arm] = dict(
            changes=len(saved),
            eligible=len(saved & eligible),
            notes=sum(len(diff(r["initial"], r["after"])) for r in cases),
            direct=sum(matches[i]["relation"] == "direct" for i in saved),
            touched=len(touched),
            **{k: sum(bool(p.get(k)) for p in touched) for k in ("window", "lookup", "search")},
        )
    clients = {}
    for m in CLIENTS:
        group = [writer_summary(r) for r in pairs if r["model"] == m]
        clients[m] = dict(
            total=len(group),
            saved=sum(r["statements"] > 0 for r in group),
            eligible=sum(r["case"] in eligible and r["statements"] > 0 for r in group),
            **{k: sum(r[k] > 0 for r in group) for k in ("skill", "query", "write")},
        )
    return dict(
        by_arm=records,
        paired=contrasts(primary),
        by_client=clients,
        action_counts={
            k: sum(r[k] for r in primary) for k in ("linked", "retired", "updates", "confirmations")
        },
        grades={k: dict(Counter(r[k] for r in ratings.values())) for k in DIMS},
        crossover=comparison(pairs),
    )


def build(out: Path = OUT, history=False):
    writers = load(out)
    both = load_pairs(out)
    mapping = origins(writers)
    matches = read(out)
    eligible = {i for i, m in matches.items() if m["related"]}
    ratings = labels(out / "forward-ratings.csv", writers, eligible)
    probes = decoded(out, "reach")
    calendar, rank, counts = windows(out, "window")
    extension, _, _ = windows(out, "later")
    builds = ledger(out, writers)
    primary = [
        dict(**writer_summary(r, ratings), build=builds[r["case"], r["arm"]])
        for r in writers
        if r["arm"] != "checked"
    ]
    client = {r["case"]: r["model"] for r in primary if r["arm"] == "asked"}
    crossed = [
        dict(**writer_summary(r), phase="primary" if r["model"] == client[r["case"]] else "crossover")
        for r in both
    ]
    speech = joined(out)
    abstained = audit(both)
    readers = list(analyzed(load_readers(out, history), tasks(out), mapping, out=out))
    later = list(analyzed(load_later(out, history), later_tasks(out), mapping, "later-", out))
    wording = list(analyzed(load_wording(out, history), later_tasks(out), mapping, "wording-", out))
    initial = [r.short() for r in readers]
    extended = [r.short() for r in later]
    matched = [r.short() for r in wording]
    costs = usage(
        dict(
            writers=primary,
            crossover=[r for r in crossed if r["phase"] == "crossover"],
            readers=initial,
            extended=extended,
            wording=matched,
        )
    )
    pairs = list(assignments(initial, mapping))
    report = dict(
        sessions=sum(c["sessions"] for c in costs),
        trials_with_both_branches={
            k: sum(bool(r["both_branches"]) for r in group)
            for k, group in (("extension", extended), ("wording", matched))
        },
        opportunities=dict(
            **calendar,
            eligible=len(eligible),
            relations=dict(Counter(m["relation"] for m in matches.values())),
        ),
        extra=extension,
        capture=capture(writers, matches, ratings, probes, both),
        abstentions=decisions(abstained),
        articulation={
            arm: overlap(speech, window="main", phase="primary", arm=arm) for arm in ("usual", "asked")
        },
        readers=dict(
            physical=len(initial),
            first=sum(not r["repeat"] for r in initial),
            repeats=decoded(out, "repeats"),
            delivery=delivery(initial),
            source=source_coverage(initial),
        ),
        contrasts=comparisons(pairs, matches, rank),
        extension={
            str(t["case"]): {
                a: [r["ok"] for r in extended if r["case"] == t["case"] and r["arm"] == a]
                for a in ("omit", "asked", "checked")
            }
            for t in later_tasks(out)
        },
        wording={
            a: {
                m: [
                    s.marks["tests"][1]["ok"]
                    for s in wording
                    if s.row["arm"] == a and s.row["model"] == m
                ]
                for m in CLIENTS
            }
            for a in ("omit", "specific", "general")
        },
    )
    data = dict(
        report=report,
        writers=writers,
        both=both,
        matches=matches,
        ratings=ratings,
        probes=probes,
        readers=readers,
        later=later,
        wording=wording,
        rank=rank,
        counts=counts,
        speech=speech,
        abstained=abstained,
    )
    sheets = dict(
        writers=primary,
        crossed=crossed,
        readers=initial,
        paired=pairs,
        articulated=speech,
        abstentions=abstained,
        usage=costs,
        extended=extended,
        wording=matched,
    )
    return data, sheets
