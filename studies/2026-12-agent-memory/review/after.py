"""Summarize later history, actual submissions and deliberate reversals separately."""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from statistics import median

from after_frame import EMPTY, read, status
from threads import check
from verify import rows

TECH = {"other", "timeout", "unavailable", "unsafe", "disagree"}
OBS = ("file", "near", "exact")
DETAIL = ("shared", "observed", "file", "near", "exact", "call_file", "call_near", "call_exact")


def distance(paths, changed):
    best = None
    for path, events in paths.items():
        for low, high in changed.get(path, []):
            gap = min(max(low - x, 0, x - high) for x in events)
            if best is None or gap < best:
                best = gap
    return best


def overlap(trace, spans):
    calls = distance(trace.get("call", {}), spans)
    main = distance(trace.get("module", {}), spans)
    both = min([x for x in [calls, main] if x is not None], default=None)
    out = {}
    for pref, d in (("", both), ("call_", calls)):
        out[pref + "gap"] = d
        for flag, test in zip(OBS, (d is not None, d is not None and d <= 10, d == 0)):
            out[pref + flag] = int(test)
    return out


def division(v):
    if v in TECH:
        return "uncertain"
    if v in ("fail", "pass", "patch_conflict", "absent", ""):
        return v
    return "exception"


def unit(r):
    return r["panel"], r["id"], r["arm"], r["copy"]


def census(rows_):
    out = Counter(
        n=len(rows_),
        choices=len({r["number"] for r in rows_}),
        jobs=len({r["id"] for r in rows_}),
        revisions=len({(r["repo"], r["base"]) for r in rows_}),
        pairs=len({(r["id"], r["number"]) for r in rows_}),
    )
    if rows_ and "panel" in rows_[0]:
        out["assignments"] = len({unit(r) for r in rows_})
        out["unique_edits"] = len({(r["id"], r["variant"]) for r in rows_ if r["variant"]})
        out["tested_edits"] = len(
            {(r["id"], r["variant"], r["number"]) for r in rows_ if r["variant"]}
        )
    for r in rows_:
        for name in DETAIL:
            if r[name]:
                out[name] += 1
                out[name + "_cross"] += int(not r["shared"])
        out["result/" + r["result"]] += 1
        out["class/" + division(r["result"])] += 1
        if "before" in r:
            for k in ("before", "observation"):
                out[k + "/" + r[k]] += 1
        if r.get("undo"):
            out["undo/" + r["undo"]] += 1
            out["reversal/" + division(r["undo"])] += 1
        if r.get("gate"):
            out["gate/" + r["gate"]] += 1
            out["gate/" + division(r["undo"]) + "/" + r["gate"]] += 1
            if r["gate"] == "reproduced" and division(r["undo"]) in ("fail", "exception"):
                out["invisible"] += 1
    return out


def comparisons(data):
    # Keep all pairs. The common support includes verified opening and accepted solution.
    result = {"all": census(data)}
    for group in sorted({r["repo"] for r in data}):
        result[group] = census([r for r in data if r["repo"] == group])
    for label, sel in [
        ("valid", lambda r: r["before"] == "pass" and r["observed"]),
        ("common", lambda r: r["before"] == r["result"] == "pass"),
        ("applied", lambda r: r["undo"] not in ("", "patch_conflict")),
        ("lost", lambda r: division(r["undo"]) in ("fail", "exception")),
        (
            "invisible",
            lambda r: r["gate"] == "reproduced" and division(r["undo"]) in ("fail", "exception"),
        ),
    ]:
        chosen = [r for r in data if sel(r)]
        result[label] = census(chosen)
        for flag in ["shared", "file", "near", "exact", "call_exact"]:
            result[label + "/" + flag] = census([r for r in chosen if r[flag]])
    return result


def tabulate(earlier, links, ref, edits, assigned, done):
    by = defaultdict(list)
    for r in assigned:
        if r["panel"] != "reference":
            by[r["id"]].append(r)
    history, actual = [], []
    for (n, k), link in links.items():
        sol = ref[k]
        common = {
            x: link[x]
            for x in ["number", "earlier", "id", "repo", "base", "seconds", "intervening"]
        }
        before = status(done["before", n, k, EMPTY])
        obs = done["observer", n, k, EMPTY]
        trace = obs["runs"][0].get("trace", {})
        consistent = bool(trace) and before == status(obs)
        common.update(
            shared=int(bool(link["shared"])),
            before=before,
            observed=int(consistent),
            observation=status(obs),
        )

        # Intersections use historical opening line numbers. Only valid observations justify reach.
        def details(v):
            return overlap(trace, edits[k, v]["spans"] if v else {})

        passed = status(done["solution", n, k, sol])
        undo, gate = [
            status(done[m, n, k, sol]) if (m, n, k, sol) in done else "" for m in ["undo", "later"]
        ]
        history.append(dict(**common, **details(sol), result=passed, undo=undo, gate=gate))
        for r in by[k]:
            v = r["variant"]
            state = (
                "absent" if not v else passed if sol == v else status(done["candidate", n, k, v])
            )
            actual.append(
                dict(
                    **common,
                    **details(v),
                    panel=r["panel"],
                    arm=r["arm"],
                    copy=r["copy"],
                    grade=r["grade"],
                    variant=v,
                    result=state,
                    solution=passed,
                )
            )
    last = []
    surveys = [
        {r["id"]: r for r in rows(p + "survival") if r["point"] == "later"} for p in ["", "python-"]
    ]
    for n, old in sorted(earlier.items()):
        k = old["id"]
        h = [r for r in history if r["number"] == n]
        end = max(h, key=lambda r: (r["seconds"], r["id"]))
        strict, py = [s[k] for s in surveys]
        for s in [strict, py]:
            assert (s["reader"], s["checkout"]) == (end["id"], end["base"])
            assert int(s["intervening"]) == end["intervening"]
            assert s["landing"] == old["landing"]
        last.append(
            dict(
                number=n,
                earlier=k,
                repo=old["repo"],
                landing=status(done["landing", n, k, EMPTY]),
                jobs=len(h),
                revisions=len({r["base"] for r in h}),
                last=end["id"],
                days=end["seconds"] / 86400,
                steps=end["intervening"],
                latest=end["before"],
                selectors=int(strict["scheduled"]),
                any=int(strict["pass_any"]),
                all=int(strict["pass_all"]),
                full_guard=int(strict["protected"]),
                py_guard=int(py["protected"]),
                eligible=int(py["eligible"]),
                **{field: sum(r[field] for r in h) for field in DETAIL},
                passing=sum(r["before"] == "pass" for r in h),
                maintained=sum(r["result"] == "pass" for r in h),
                applied=sum(r["undo"] not in ("", "patch_conflict") for r in h),
                invisible=sum(bool(census([r])["invisible"]) for r in h),
            )
        )
    assert len(last) == 24
    return history, actual, last


def breakdown(actual):
    out = {"all": census(actual)}
    for label, choose in [
        ("passing", lambda r: r["before"] == "pass"),
        ("common", lambda r: r["before"] == r["solution"] == "pass"),
        ("observed", lambda r: r["before"] == r["solution"] == "pass" and r["observed"]),
    ]:
        selected = [r for r in actual if choose(r)]
        out[label] = census(selected)
        for g in [0, 1]:
            prefix = label + "/" + str(g)
            data = [r for r in selected if r["grade"] == g]
            out[prefix] = census(data)
            submitted = [r for r in data if r["variant"]]
            out[prefix + "/submitted"] = census(submitted)
            out[prefix + "/distinct"] = census(
                list({(r["id"], r["number"], r["variant"]): r for r in submitted}.values())
            )
            for flag in ["shared", "file", "near", "exact", "call_exact"]:
                out[prefix + "/" + flag] = census([r for r in submitted if r[flag]])
            if label == "passing":
                for panel in sorted({r["panel"] for r in data}):
                    out[prefix + "/" + panel] = census([r for r in data if r["panel"] == panel])
    return out


def describe(last):
    out = Counter(n=len(last))
    for r in last:
        for k in ("any", "all", "full_guard", "py_guard", "eligible"):
            out[k] += r[k]
            if r["latest"] == "pass":
                out["latest/" + k] += r[k]
        for k in ("landing", "latest"):
            out[k + "/" + r[k]] += 1
        for k in DETAIL + ("invisible", "applied"):
            out[k] += int(bool(r[k]))
    for k in ("jobs", "days", "steps", "revisions"):
        out[k + "/median"] = median(r[k] for r in last)
    return out


def export(dataset, write):
    history, actual, last = dataset
    who = defaultdict(list)
    for r in actual:
        if r["before"] == "pass" and r["result"] not in ("absent", "pass"):
            who[
                "exception" if division(r["result"]) == "exception" else division(r["result"])
            ].append(r)
    departures = [
        r for r in history if r["before"] != "pass" or r["result"] != "pass" or not r["observed"]
    ]
    stats = dict(
        history=comparisons(history),
        actual=breakdown(actual),
        last=describe(last),
        departures=len(departures),
        exceptions={k: census(v) for k, v in who.items()},
    )
    for name, items in [("pairs", history), ("last", last), ("changes", sum(who.values(), []))]:
        buf = io.StringIO()
        w = csv.DictWriter(
            buf,
            fieldnames=list(
                (history if name == "pairs" else last if name == "last" else actual)[0]
            ),
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(items)
        check("after-" + name + ".csv", buf.getvalue(), write)
    check("after-results.json", json.dumps(stats, indent=2, sort_keys=True) + "\n", write)
    print("Last", dict(stats["last"]))
    for label, facts in [
        ("history", stats["history"]["all"]),
        ("submitted", stats["actual"]["passing/1/submitted"]),
    ]:
        print(label, dict(facts))
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    export(tabulate(*read()), args.write)
