"""Follow each source through a dated write, review and finite reading list."""

import argparse
import csv
import json
from bisect import bisect_left
from collections import defaultdict

if __package__:
    from .advance import PAPER, PRINCIPAL, read
    from .advance_frame import frame, projects
    from .advance_policy import groups, inputs
    from .advance_ranks import rankings
    from .advance_store import flags, verify
    from .citation_routes import comparison, up_to
else:
    from advance import PAPER, PRINCIPAL, read
    from advance_frame import frame, projects
    from advance_policy import groups, inputs
    from advance_ranks import rankings
    from advance_store import flags, verify
    from citation_routes import comparison, up_to

LISTS = ("four", "fresh_up", "raised_up")
COSTS = ("four", "fresh", "raised", "repeat", "pending", "fresh_extra", "raised_extra")


def lift(seq, hits):
    unique = set(seq)
    assert len(unique) == len(seq)
    return (
        [j for j in seq if j in hits]
        + sorted(hits - unique, reverse=True)
        + [j for j in seq if j not in hits]
    )


def lookup(name, keys):
    with (PAPER / ("advance-" + name + ".csv")).open(encoding="utf-8") as source:
        values = {}
        for r in csv.DictReader(source):
            key = tuple(r[k] for k in keys)
            assert key not in values
            values[key] = r
    return values


def levels(ordered, events):
    full = {"four": ordered}
    info = flags(events)
    for k in ("fresh", "raised"):
        full[k + "_up"] = lift(ordered, info[k])
    return {k: {j: i for i, j in enumerate(v, 1)} for k, v in full.items()}


def rows(data, cases):
    queries = lookup("queries", ["project", "later"])
    ranks = lookup("ranks", ["project", "later", "earlier"])
    by_job = defaultdict(list)
    for r in cases:
        by_job[r["project"], r["pos"]].append(r)
    history = iter(verify(data, {}))
    normal, patch = iter(read("search")), iter(read("patch"))
    for unit in projects(data):
        cal, sites, revs = unit
        name, jobs, saved, paths, triggers, limited, _ = next(history)
        assert cal["project"] == name
        selected = set(cal["sources"])
        # Only a nonempty return can change the order. Empty lists retain the
        # complete verified Git rank on disk, including ranks beyond position 20.
        raised = {revs[i] for i, v in triggers.items() if v.get("alerts") and (name, i) in by_job}
        left, right = next(normal), next(patch)
        updates = {}
        if raised:
            for i, order, _, _, token in rankings(unit, left, right, raised):
                assert queries[name, revs[i]]["signature"] == token
                updates[i] = levels(order["four"], triggers[i])
        assert len(updates) == len(raised)
        for i, v in triggers.items():
            query = queries.pop((name, revs[i]))
            packets = flags(v)
            valid = "alerts" in v
            incomplete = bisect_left(limited, i)
            for r in by_job.pop((name, i), []):
                j = r["old_pos"]
                rank = ranks.pop((name, revs[i], revs[j]))
                assert (j in selected) == bool(r[PRINCIPAL])
                proposed = bool(jobs[j].get("spans")) if j in selected else False
                assert j not in saved or proposed
                unknown = j in limited or (not valid and j in saved)
                shared = any(cal["paths"][p] in paths.get(j, set()) for p in sites[i]["paths"])
                if shared:
                    assert int(rank["production"]) > 0
                out = dict(
                    r,
                    proposed=int(proposed),
                    saved=int(j in saved),
                    linked=int(shared),
                    checked=int(valid),
                    ready=int(valid and j in saved),
                    unknown=int(unknown),
                    prior_limit=incomplete,
                    git_limit=int(query["partial"]),
                    shortened=int(query["shortened"]),
                    source_short=int(rank["source_short"]),
                    prior_short=int(query["prior_short"]),
                    rank_limit=int(
                        not valid
                        or incomplete > 0
                        or int(query["partial"])
                        or int(query["shortened"])
                    ),
                    prior=v["available"],
                    four=int(rank["four"]),
                    four_n=int(query["four_n"]),
                )
                for k, items in packets.items():
                    out[k] = int(j in items)
                    out[k + "_n"] = len(items)
                assert out["raised"] == out["fresh"] + out["repeat"]
                assert not out["raised"] or out["ready"]
                for k in ("fresh", "raised"):
                    up = k + "_up"
                    prefix = updates.get(i)
                    if prefix:
                        assert prefix["four"].get(j, 0) == out["four"]
                        extra = sum(not 0 < prefix["four"].get(t, 0) <= 5 for t in packets[k])
                        out[up] = prefix[up].get(j, 0)
                        out[up + "_n"] = len(prefix[up])
                    else:
                        assert not packets[k]
                        extra = 0
                        out[up] = out["four"]
                        out[up + "_n"] = out["four_n"]
                    out[k + "_extra_n"] = extra
                    out[k + "_appended"] = int(bool(out[k]) or 0 < out["four"] <= 5)
                    assert (0 < out[up] <= 5) <= bool(out[k + "_appended"])
                yield out
    assert not list(normal) and not list(patch) and not list(history)
    assert not queries and not by_job and not ranks


def rank_table(entries):
    out = {}
    for n in (1, 5, 20):
        out[str(n)] = {k: sum(up_to(k, n)(r) for r in entries) for k in LISTS}
        for k in LISTS[1:]:
            out[str(n)][k + "_diff"] = comparison(entries, up_to("four", n), up_to(k, n))
    return out


def summary(entries):
    once = list({(r["project"], r["pos"]): r for r in entries}.values())
    info = dict(
        n=len(entries),
        projects=len({r["project"] for r in entries}),
        sources=len({(r["project"], r["earlier"]) for r in entries}),
        reviews=len(once),
    )
    for k in (
        "before",
        "eligible",
        PRINCIPAL,
        "proposed",
        "saved",
        "checked",
        "ready",
        "linked",
        "raised",
        "fresh",
        "repeat",
        "pending",
        "fresh_appended",
        "raised_appended",
        "unknown",
        "rank_limit",
        "git_limit",
        "shortened",
        "source_short",
        "prior_short",
    ):
        info[k] = sum(bool(r[k]) for r in entries)
    info["upper"] = {
        k: sum(bool(r[k] or r["unknown"]) for r in entries) for k in ("raised", "fresh")
    }
    info["ranks"] = rank_table(entries)
    info["cost"] = {k: sum(r[k + "_n"] for r in once) for k in COSTS}
    for k in LISTS:
        info["cost"][k + "_read5"] = sum(min(5, r[k + "_n"]) for r in once)
    return info


def report(entries):
    data = groups(entries)
    for name in ("early", "late", "gap", "claim"):
        for k in ("rank_limit", "saved", "linked", "source_short", "ready"):
            for flag in (0, 1):
                data[f"{name}_{k}{flag}"] = [r for r in data[name] if bool(r[k]) == flag]
    result = {k: summary(v) for k, v in data.items()}
    for name in ("early", "late"):
        x = data[name]
        result[name]["by_project"] = {}
        for p in sorted({r["project"] for r in x}):
            y = summary([r for r in x if r["project"] == p])
            result[name]["by_project"][p] = dict(
                n=y["n"],
                eligible=y["eligible"],
                offered=y[PRINCIPAL],
                saved=y["saved"],
                ready=y["ready"],
                fresh=y["fresh"],
                raised=y["raised"],
                extra=y["cost"]["fresh_extra"],
                **y["ranks"]["5"]["fresh_up_diff"],
            )
    return result


def test():
    assert lift([1, 2, 3, 4], {2, 8, 4, 6}) == [2, 4, 8, 6, 1, 3]
    assert lift([], {3, 1, 4}) == [4, 3, 1]
    seq = levels([3, 0, 1], dict(alerts=[dict(pos=0), dict(pos=2)], pending=[0]))
    assert list(seq["fresh_up"]) == [2, 3, 0, 1] and list(seq["raised_up"]) == [0, 2, 3, 1]
    assert summary([])["upper"]["fresh"] == 0


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    test()
    data = frame()
    cases = list(rows(data, inputs(data)[1]))
    assert len(cases) == 2171
    result = report(cases)
    emit_table("advance-paths", cases, a.write)
    check("advance-results.json", json.dumps(result, indent=2, sort_keys=True) + "\n", a.write)
    for name in ("early", "late", "late_outside", "gap"):
        d = result[name]
        print(name, d["n"], d[PRINCIPAL], d["ready"], d["fresh"], d["ranks"]["5"], d["cost"])
