"""Combine recorded review returns with search ranks. No query depends on the target labels."""

import argparse
import csv
import json
from bisect import bisect_left
from collections import Counter, defaultdict
from statistics import median

if __package__:
    from .citation_history import PAPER, WEEK, build
    from .citation_labels import form, labelled, period, steps
    from .citation_search import PRIMARY, positions, rankings, targets
    from .citation_store import stores
else:
    from citation_history import PAPER, WEEK, build
    from citation_labels import form, labelled, period, steps
    from citation_search import PRIMARY, positions, rankings, targets
    from citation_store import stores

LIMITS = (1, 5, 20)
RANKS = PRIMARY + ("returned", "fresh", "priority", "within", "in_code")
SETS = (
    "saved",
    "linked",
    "pending",
    "returned",
    "fresh",
    "repeat",
    "either",
    "union5",
    "union5_returned",
    "union5_fresh",
    "fusion5_returned",
    "fusion5_fresh",
    "exact_returned",
    "nearby_returned",
    "changed",
    "unresolved",
)


def panel_summaries(pairs):
    previous = None
    reviews = iter(stores(pairs))
    for cal, sites, i, ordered, best in rankings(pairs):
        name = cal["project"]
        if name != previous:
            other, details, revs, jobs, saved, anchors, triggers = next(reviews)
            assert cal == other and sites == details
            previous = name
            unseen = {
                k
                for k, e in jobs.items()
                if e["write"]
                and (
                    e["tree"] != "checked"
                    or len(details[k]["production"]) > len(details[k]["files"])
                    or any(v[-1] != "ok" for v in details[k]["files"])
                )
            }
            incomplete = sorted(unseen)
        r = triggers[i]
        returned = {t["pos"]: t for t in r.get("alerts", [])}
        pending = set(r.get("pending", []))
        fresh = returned.keys() - pending
        ordered["returned"] = sorted(returned, reverse=True)
        ordered["fresh"] = sorted(fresh, reverse=True)
        order = positions(ordered)
        order.update(best)
        rank = order["fusion"]
        add = sorted(
            fresh | rank.keys(), key=lambda j: (j not in fresh, rank.get(j, len(rank) + 1), -j)
        )
        order["priority"] = {k: r for r, k in enumerate(add, 1)}
        assert set(order) == set(RANKS)
        costs = {k + "_n": len(order[k]) for k in RANKS}
        for route in ("within", "in_code"):
            costs.update(
                {route + "_n" + str(c): sum(j <= c for j in order[route].values()) for c in LIMITS}
            )
        costs.update(
            pending_n=len(pending),
            either_n=len(returned.keys() | pending),
            stored_n=r["available"],
            other_returns=len(returned.keys() - set(cal["sources"])),
        )
        incomplete_n = bisect_left(incomplete, i)
        touched = {cal["paths"][p] for p in sites[i]["paths"]}
        yield (
            name,
            revs,
            i,
            order,
            returned,
            pending,
            saved,
            anchors,
            costs,
            incomplete_n,
            unseen,
            r,
            touched,
        )
    assert not list(reviews)


def rows(pairs, sample):
    with (PAPER / "citation-git.csv").open(encoding="utf-8") as f:
        logs = {(r["later"], r["earlier"]): r for r in csv.DictReader(f)}
    assert len(logs) == 2420
    selection = {(r["later"], r["earlier"]): r for r in labelled(sample)}
    tasks = targets(pairs)
    for (
        name,
        revs,
        i,
        order,
        returned,
        pending,
        saved,
        anchors,
        costs,
        misses,
        unknown,
        reviewed,
        touched,
    ) in panel_summaries(pairs):
        checked = "alerts" in reviewed
        for r in tasks.pop((name, i)):
            j = r["old_pos"]
            key = (revs[i], revs[j])
            assert key == (r["later"], r["earlier"]) and r["lag"] >= WEEK
            log = logs.pop(key)
            notes = selection.pop(key, None)
            rank = {k: vs.get(j, 0) for k, vs in order.items()}
            assert all(rank[k] == int(log[k]) for k in PRIMARY + ("within", "in_code"))
            assert all(costs[k + "_n"] == int(log[k + "_n"]) for k in PRIMARY)
            from_git = int(log["union5"])
            fused = 0 < rank["fusion"] <= 5
            alert = returned.get(j)
            saved_source = j in saved
            linked = bool(touched.intersection(anchors.get(j, set())))
            assert not linked or rank["production"] and saved_source
            fresh = bool(rank["fresh"])
            raised = bool(alert)
            uncertainty = int(j in unknown or (not checked and saved_source))
            git_missing = int(log["partial"])
            unknown_ranking = int(not checked or misses > 0 or git_missing)
            assert raised == (fresh or (raised and j in pending))
            assert not (fresh and j in pending)
            yield dict(
                project=name,
                earlier=revs[j],
                later=revs[i],
                index=notes["index"] if notes else 0,
                grade=notes["grade"] if notes else "",
                group=notes["category"] if notes else "",
                decision=notes["decision"] if notes else 0,
                reason=notes["reason"] if notes else 0,
                consequence=notes["consequence"] if notes else 0,
                days=r["lag"] // 86400,
                intervening=r["intervening"],
                age=period(r),
                gap=steps(r),
                form=form(r),
                shared=int(log["common"]),
                shared_code=int(log["common_code"]),
                checked=int(checked),
                unknown=uncertainty,
                git_limit=git_missing,
                prior_missing=misses,
                rank_limit=unknown_ranking,
                saved=int(saved_source),
                linked=int(linked),
                pending=int(j in pending),
                repeat=int(raised and j in pending),
                either=int(raised or j in pending),
                changed=int(raised and not alert["unchanged"]),
                unresolved=int(raised and alert["unresolved"] > 0),
                union5=from_git,
                union5_n=int(log["union5_n"]),
                union5_returned=int(from_git or raised),
                union5_fresh=int(from_git or fresh),
                fusion5_returned=int(fused or raised),
                fusion5_fresh=int(fused or fresh),
                exact_returned=int(rank["exact"] > 0 or raised),
                nearby_returned=int(rank["nearby"] > 0 or raised),
                **rank,
                **costs,
            )
    assert not tasks and not logs and not selection


def comparison(data, left, right):
    tally = Counter((int(bool(left(t))), int(bool(right(t)))) for t in data)
    return dict(
        neither=tally[0, 0], both=tally[1, 1], only_left=tally[1, 0], only_right=tally[0, 1]
    )


def up_to(k, n):
    return lambda t: 0 < t[k] <= n


def report(data, full=False):
    rows = len(data)
    stats = dict(
        n=rows,
        sites=len({x["project"] for x in data}),
        origins=len({x["earlier"] for x in data}),
        reviews=len({x["later"] for x in data}),
        checked=sum(x["checked"] for x in data),
        shared=sum(bool(x["shared"]) for x in data),
        shared_code=sum(bool(x["shared_code"]) for x in data),
        unsupported=sum(x["unknown"] for x in data),
        limit=sum(x["rank_limit"] for x in data),
        git_limit=sum(x["git_limit"] for x in data),
    )
    coverage = {name: sum(bool(t[name]) for t in data) for name in SETS + PRIMARY}
    ranking = {
        name: {str(n): sum(0 < t[name] <= n for t in data) for n in LIMITS} for name in RANKS
    }
    stats.update(ranking=ranking, coverage=coverage)
    stats["alert_upper"] = sum(bool(x["returned"]) or bool(x["unknown"]) for x in data)
    stats["fresh_upper"] = sum(bool(x["fresh"]) or bool(x["unknown"]) for x in data)
    stats["diff"] = comparison(data, up_to("fusion", 5), up_to("priority", 5))
    if full:
        for n in LIMITS:
            for name in ("fusion", "priority", "returned", "fresh"):
                limited = "git_limit" if name == "fusion" else "rank_limit"
                rank = up_to(name, n)
                stats.setdefault("rank_bounds", {}).setdefault(name, {})[str(n)] = [
                    sum(not x[limited] and rank(x) for x in data),
                    sum(bool(x[limited]) or rank(x) for x in data),
                ]
        stats["overlap"] = {
            k: {
                alert: comparison(data, query, lambda r: r[alert])
                for alert in ("returned", "fresh")
            }
            for k, query in [
                ("any", lambda t: t["shared"]),
                ("file", lambda t: t["shared_code"]),
                ("exact", lambda t: t["exact"]),
                ("context", lambda t: t["nearby"]),
                ("within5", up_to("within", 5)),
                ("history5", up_to("history", 5)),
                ("fusion5", up_to("fusion", 5)),
                ("fusion20", up_to("fusion", 20)),
                ("combined5", lambda t: t["union5"]),
            ]
        }
        if rows:
            unique = list({r["later"]: r for r in data}.values())
            stats["effort"] = {}

            def extent(v):
                v = sorted(v)
                return dict(
                    total=sum(v),
                    mean=round(sum(v) / len(v), 3),
                    median=median(v),
                    p90=v[(9 * len(v) - 1) // 10],
                    maximum=v[-1],
                )

            for method in RANKS:
                size = method + "_n"
                stats["effort"][method] = {"all": extent(t[size] for t in unique)}
                for n in LIMITS:
                    stats["effort"][method][str(n)] = extent(
                        t.get(size + str(n), min(n, t[size])) for t in unique
                    )
            for method in ("pending", "either", "stored", "union5"):
                stats["effort"][method] = {"all": extent(t[method + "_n"] for t in unique)}
    return stats


def summary(data):
    sampled = [t for t in data if t["index"]]
    core = [t for t in sampled if t["decision"]]
    reversal = [t for t in sampled if t["group"] == "B"]
    assert (len(data), len(sampled), len(core), len(reversal)) == (2420, 768, 384, 87)
    sections = {}
    for label, batch in [
        ("pairs", data),
        ("sample", sampled),
        ("engineering", core),
        ("undo", reversal),
    ]:
        sections[label] = report(batch, True)
        for k, predicate in [
            ("registered", lambda t: t["saved"]),
            ("production", lambda t: t["shared_code"]),
            ("linked", lambda t: t["linked"]),
            ("shared", lambda t: t["shared"]),
            ("complete", lambda t: not t["rank_limit"]),
            ("checked", lambda t: t["checked"]),
            ("without_django", lambda t: t["project"] != "django/django"),
            ("without_two", lambda t: t["project"] not in ("django/django", "aio-libs/aiohttp")),
        ]:
            sections[label + "_" + k] = report([t for t in batch if predicate(t)], True)
    for k, predicate in [
        ("reason", lambda t: t["reason"]),
        ("both", lambda t: t["reason"] and t["consequence"]),
        ("consequence", lambda t: t["consequence"]),
        ("no_reason", lambda t: not t["reason"]),
        ("no_paths", lambda t: not t["shared"]),
        ("no_production", lambda t: not t["shared_code"]),
        ("fresh_miss", lambda t: not t["fresh"]),
        ("old", lambda t: t["days"] >= 365),
    ]:
        sections[k] = report([t for t in core if predicate(t)], True)
    for group in ("age", "gap", "form", "group", "project"):
        batches = defaultdict(list)
        for t in core:
            batches[t[group]].append(t)
        sections["by_" + group] = {
            k: report(batch, group != "project") for k, batch in sorted(batches.items())
        }
    for label, batch in (("sample", sampled), ("engineering", core), ("undo", reversal)):
        sections["omit_" + label] = {
            name: report([t for t in batch if t["project"] != name])
            for name in sorted({t["project"] for t in batch})
        }
    return sections


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--write", action="store_true")
    args = a.parse_args()
    _, pairs, sample, _ = build()
    results = list(rows(pairs, sample))
    info = summary(results)
    emit_table("citation-routes", results, args.write)
    check("citation-comparison.json", json.dumps(info, sort_keys=True, indent=2) + "\n", args.write)
    print(info["engineering"]["coverage"], info["engineering"]["diff"])
