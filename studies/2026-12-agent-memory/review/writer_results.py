"""From a decision on release day to a supported return on another assignment."""

import argparse
import math
from collections import Counter, defaultdict

if __package__:
    from .forecast import POLICIES, size
    from .portfolios import P, R, distribution, emit, encode, read
    from .prediction import assess_writers, csv_text, fields
    from .writer_frame import TOKENS, assignments, results
    from .writer_labels import PHASES, agreement, checked, enrolled
    from .writer_reach import METHODS, key
else:
    from forecast import POLICIES, size
    from portfolios import P, R, distribution, emit, encode, read
    from prediction import assess_writers, csv_text, fields
    from writer_frame import TOKENS, assignments, results
    from writer_labels import PHASES, agreement, checked, enrolled
    from writer_reach import METHODS, key

ACTIONS = ("preserve", "revise")
ROUTES = ("read", "lookup", "full")


def multiple(row):
    return row["count"] > 1


def tally(items):
    return size([key(r) for r in items])


def outcomes(eligible, earlier, now):
    old = {k for k in eligible if earlier[k]["status"] == "save"}
    latest = {k for k in eligible if now[k]["status"] == "save"}
    return dict(
        n=len(eligible),
        old=len(old),
        new=len(latest),
        both=len(old & latest),
        lost=len(old - latest),
        gained=len(latest - old),
        same_place=sum(int(earlier[k]["location"]) == now[k]["location"] for k in old & latest),
        current=Counter(now[k]["status"] for k in eligible),
        previous=Counter(earlier[k]["status"] for k in eligible),
    )


def writer_summary(writers, plan, observed, base, ratings, sample):
    invited = [k for k, v in plan.items() if v["state"] == "enrolled"]
    called = [k for k in invited if writers[k]["status"] != "missing"]
    exact = [k for k in called if plan[k]["payload"] == plan[k]["body"]]
    chosen = [r for r in observed if r["status"] == "save" and multiple(r)]
    return dict(
        scheduled=len(invited),
        observed=len(observed),
        status=Counter(v["status"] for v in writers.values()),
        expanded=sum(v["expanded"] for v in observed),
        tokens={k: sum(v[k] for v in observed) for k in TOKENS},
        clients=Counter(v["client"] for v in observed),
        seconds=distribution([v["seconds"] for v in observed]),
        sample=dict(
            n=len(sample),
            status=Counter(writers[k]["status"] for k in sample),
            grades=Counter(v["grade"] for k, v in ratings.items() if k in sample),
            locations=Counter(v["detail"] for k, v in ratings.items() if k in sample),
        ),
        choices=dict(
            multiple=len(chosen),
            first=sum(v["location"] == 0 for v in chosen),
            shown_first=sum(v["choice"] == 0 for v in chosen),
            uniform=math.fsum(1 / v["count"] for v in chosen),
        ),
        common=outcomes(called, base, writers),
        unchanged=outcomes(exact, base, writers),
    )


def prediction(paths, writers, visits, target):
    # A writer qualifies on the number of potential visitors, not on decisions.
    blocks = defaultdict(list)
    for k, rows in paths.items():
        r = writers[k]
        if len(rows) < visits or r["status"] in ("withheld", "missing", "no_site"):
            continue
        pruned = rows[:visits]
        hit = sum(x["evidence"] == target for x in pruned)
        blocks[r["project"]].append((int(r["status"] == "save"), hit))
    n = saved = possible = both = kept = total = 0
    chance = []
    volume = []
    for block in blocks.values():
        here = sum(a for a, _ in block)
        marks = sum(b > 0 for _, b in block)
        points = sum(b for _, b in block)
        n += len(block)
        saved += here
        possible += marks
        total += points
        both += sum(a and b > 0 for a, b in block)
        kept += sum(a * b for a, b in block)
        chance.append(here * marks / len(block))
        volume.append(here * points / len(block))
    return dict(
        n=n,
        projects=len(blocks),
        saved=saved,
        positive=possible,
        saved_positive=both,
        pairs=total,
        saved_pairs=kept,
        random_positive=math.fsum(chance),
        random_pairs=math.fsum(volume),
    )


def cases(rows, decisions, writers, ratings, late):
    assert set(late) == {p for p in decisions if writers[p[1]]["status"] == "save"}
    for t in rows:
        p = key(t)
        if p not in decisions:
            continue
        v = decisions[p]
        old = p[1]
        author = writers[old]
        note = ratings.get(old, {})
        mark = late.get(p, {})
        assert t["status"] == author["status"] and t["evidence"] == v["assessment"]
        assert (t["status"] == "save") == bool(mark) == bool(note)
        supported = note.get("grade") == "supported"
        stated = mark.get("grade") == "states"
        matched = stated and mark["detail"] == "yes"
        strict = supported and matched
        far = not int(t["history"])
        yield dict(
            t,
            source=v["support"],
            multiple=int(multiple(author)),
            stable=int(v["agreement"]),
            enrolled=int(t["status"] not in ("no_site", "withheld")),
            saved=int(bool(note)),
            supported=int(supported),
            grade=note.get("grade", ""),
            location=note.get("detail", ""),
            transfer=mark.get("grade", ""),
            scope=mark.get("scope", ""),
            stated=int(stated),
            point=int(matched),
            strict=int(strict),
            incremental=int(far),
            deeper=int(far and bool(t["depth"])),
            specific=int(strict and note["detail"] == "direct"),
        )


def through(links, kind, policy, method, route):
    column = "_".join((policy, method, route))
    selected = [r for r in links if int(r[column])]
    good = [r for r in selected if r["strict"]]
    fresh = [r for r in good if r["incremental"]]
    subjects = {r["id"] for r in good}
    answer = {
        k: tally([r for r in selected if r[k]])
        for k in ("supported", "stated", "point", "strict", "specific", "stable")
    }
    return dict(
        total=tally(selected),
        **answer,
        kind=kind,
        scope=Counter(r["scope"] for r in selected),
        labels=Counter(r["transfer"] for r in selected),
        extra=tally(fresh),
        deeper=tally([r for r in fresh if r["deeper"]]),
        projects=len({r["project"] for r in good}),
        years=tally([r for r in good if int(r["days"]) >= 365]),
        stable_strict=tally([r for r in good if r["stable"]]),
        strict_missing=len(subjects | {r["id"] for r in links if r["status"] == "missing"}),
        drift=tally([r for r in good if int(r[policy + "_drift"])]),
        unresolved=tally([r for r in good if not int(r[policy + "_resolved"])]),
    )


def description(items):
    out = dict(
        identified=tally(items),
        statuses=Counter(v["status"] for v in items),
        locations=Counter(r["location"] for r in items),
        quality=Counter(r["grade"] for r in items),
        verdict=Counter(r["transfer"] for r in items),
        scope=Counter(r["scope"] for r in items),
        source=Counter(r["source"] for r in items),
    )
    for k in ("enrolled", "saved", "supported", "stated", "point", "strict", "specific"):
        out[k] = tally([r for r in items if r[k]])
    for policy in POLICIES:
        written = [r for r in items if int(r[policy + "_saved"])]
        out[policy] = dict(stored=tally(written), usable=tally([r for r in written if r["strict"]]))
    return out


def placements(links, jobs, method, route):
    first, chosen = [
        {r["id"] for r in links if r["strict"] and int(r[f"{p}_{method}_{route}"])}
        for p in POLICIES
    ]
    totals = Counter(jobs[k]["project"] for k in jobs)
    a = Counter(jobs[k]["project"] for k in first)
    b = Counter(jobs[k]["project"] for k in chosen)
    difference = len(chosen) - len(first)
    rest = [(difference - b[k] + a[k]) / (len(jobs) - n) for k, n in totals.items()]
    level = [(len(chosen) - b[k]) / (len(jobs) - n) for k, n in totals.items()]
    return dict(
        first=len(first),
        chosen=len(chosen),
        both=len(first & chosen),
        loses=len(first - chosen),
        gains=len(chosen - first),
        net=difference,
        omit=[min(rest), max(rest)],
        level=[min(level), max(level)],
        projects=len(totals),
        equal=math.fsum((b[k] - a[k]) / n for k, n in sorted(totals.items())) / len(totals),
    )


def delivery(ledger, rows, jobs):
    main = {}
    bytype = {}
    for action in ACTIONS:
        subset = [r for r in ledger if r["evidence"] == action]
        for name, group in (("all", subset), ("several", [r for r in subset if r["multiple"]])):
            splits = dict(stages=description(group))
            for m in METHODS:
                for route in ROUTES:
                    splits[m + "_" + route] = dict(
                        placement=placements(group, jobs, m, route),
                        **{p: through(group, action, p, m, route) for p in POLICIES},
                    )
            bytype[action + "_" + name] = splits
    for p in POLICIES:
        for m in METHODS:
            for route in ROUTES:
                col = f"{p}_{m}_{route}"
                shown = [r for r in rows if int(r[col])]
                candidates = [r for r in shown if r["evidence"] == "unassessed"]
                ids = {
                    v["id"]
                    for v in ledger
                    if v["evidence"] == "preserve" and v["strict"] and int(v[col])
                }
                main[col] = dict(
                    retrieved=tally(shown),
                    unassessed=tally(candidates),
                    types=Counter(r["evidence"] for r in shown),
                    known=len(ids),
                    if_all=len(ids | {r["id"] for r in candidates}),
                )
    return dict(condition=bytype, return_bounds=main)


def contrast(ledger, writers):
    before = {key(v): v for v in read(P / "forecast-cases.csv")}
    eligible = [
        r
        for r in ledger
        if key(r) in before and writers[r["earlier"]]["status"] not in ("missing", "withheld")
    ]
    assert len(before) == 411 and len([t for t in ledger if key(t) in before]) == 411
    comparisons = {}
    for marker in ACTIONS:
        subset = [v for v in eligible if v["evidence"] == marker]
        for source in ("earlier", "new"):
            raw = [before[key(t)] if source == "earlier" else t for t in subset]

            def get(col):
                return tally([x for x in raw if int(x["strict"]) and (col is None or int(x[col]))])

            cols = {}
            for p in POLICIES:
                for channel in ("read", "lookup"):
                    col = p + "_" + channel
                    cols[col] = get(col if source == "earlier" else p + "_edit_" + channel)
            comparisons[source + "_" + marker] = dict(frame=tally(raw), strict=get(None), **cols)
    return comparisons


def summarize(frame, observed, early, match, repeats, rows):
    authors, writers, _, decisions, sample = frame
    jobs = fields(
        t
        for t in read(R / "replay-stream.jsonl")
        if t["role"] == "reader" and t["tree"] == "checked"
    )
    ratings = {v["earlier"]: v for v in early if v["number"] == v["first"]}
    marks = {key(v): v for v in match}
    ledger = list(cases(rows, decisions, writers, ratings, marks))
    assert len(ledger) == 520 and len(jobs) == 952
    base = assess_writers(authors)
    q = writer_summary(writers, assignments(authors), observed, base, ratings, sample)
    by_author = defaultdict(list)
    for row in rows:
        by_author[row["earlier"]].append(row)
    for visits in by_author.values():
        visits.sort(key=lambda r: (r["opened"], r["id"]))
    q.update(
        agreement=agreement(early, match, repeats),
        coverage=contrast(ledger, writers),
        demand={
            k: {str(n): prediction(by_author, writers, n, k) for n in (1, 5, 10)} for k in ACTIONS
        },
    )
    stats = delivery(ledger, rows, jobs)
    return ledger, dict(author=q, **stats)


def main(write):
    frame = enrolled()
    authors = frame[0]
    observed = results(authors, assignments(authors))[2]
    scores = [checked(frame, mode) for mode in PHASES]
    ledger, values = summarize(frame, observed, *scores, read(P / "author-paths.csv"))
    emit(P / "author-cases.csv", csv_text(ledger), write)
    emit(P / "author-results.json", encode(values), write)
    print("Writers", values["author"]["status"])
    print("Issue driven", values["condition"]["preserve_all"]["issue_lookup"]["placement"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
