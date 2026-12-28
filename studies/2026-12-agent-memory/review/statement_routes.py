"""What could each actual store add beyond the five citations or equivalent evidence?"""

import argparse
import json
from collections import Counter

from advance import FIRST, PRINCIPAL, verified
from advance_ranks import insufficient, rankings
from advance_results import levels
from citation_history import build, read
from citation_patches import receipts
from citation_store import stores
from projected_results import derive, targets
from threads import check
from ticket_paths import emit_table
from verify import rows


def key(t):
    return t["later"], t["earlier"]


def original():
    """Full enriched replay. Rebuild all-return ranks that the initial study didn't use."""
    pairs = build()[1]
    ordinary, patches = iter(read("search")), iter(read("patches"))
    tasks = targets("citation")
    original = receipts("citation-routes")
    assert len(original) == 2420
    for cal, sites, revs, jobs, saved, paths, triggers in stores(pairs):
        name = cal["project"]
        limited = sorted(
            j
            for j, t in jobs.items()
            if t["write"] and (t["tree"] != "checked" or insufficient(sites[j]))
        )
        raised = {revs[i] for i, r in triggers.items() if r.get("alerts")}
        results = {}
        src, patch = next(ordinary), next(patches)
        if raised:
            for i, lists, *_ in rankings((cal, sites, revs), src, patch, raised):
                results[i] = levels(lists["four"], triggers[i])
            assert len(raised) == len(results)
        for i, t in triggers.items():
            for item in tasks.pop((name, i)):
                r = derive(name, item, cal, sites, jobs, saved, paths, t, limited, results.get(i))
                j = r["old_pos"]
                assert (revs[i], revs[j]) == key(r) and jobs[j]["write"]
                a = original.pop(key(r))
                for k in ("checked", "saved", "linked", "pending", "unknown", "repeat"):
                    assert int(a[k]) == r[k]
                for k, fn in (("returned", "raised"), ("fresh", "fresh")):
                    assert bool(int(a[k])) == bool(r[fn]) and int(a[k + "_n"]) == r[fn + "_n"]
                assert item["four_up"] == r["fresh_up"]
                yield key(r), r
    assert not original and not tasks and not list(ordinary) and not list(patches)


def prior_decisions(uses):
    """Available even outside the prospective store timeline. No imaginary store results."""
    wanted = {(r["project"], r["earlier"]) for r in uses}
    answers = {}
    for cal, log, choices in verified():
        for i, (rev, when, *_) in enumerate(cal["events"]):
            candidate = (cal["project"], rev)
            if candidate not in wanted:
                continue
            before = int(when < FIRST)
            offered = choices.get(i, {}).get(PRINCIPAL, 0)
            assert bool(offered) == (i in log["selected"])
            answers[candidate] = dict(before=before, eligible=int(i in choices), selected=offered)
    assert set(answers) == wanted
    return answers


RUNS = {"enriched": "citation", "forward": "advance"}
CHECKS = ("full", "projection")
FLAGS = "checked proposed saved linked ready unknown rank_limit prior raised pending repeat fresh raised_n fresh_n repeat_n pending_n raised_extra_n fresh_extra_n fresh_up raised_up".split()


def join():
    cases = rows("statement-gaps")
    choices = prior_decisions(cases)
    assert len(cases) == len({r["later"] for r in cases}) == 986
    for arm, label in RUNS.items():
        base = dict(original()) if label == "citation" else receipts("advance-paths")
        alt = receipts("projected-" + label + "-ranks")
        assert set(base) == set(alt) and len(base) == (2420 if label == "citation" else 2171)
        for r in cases:
            period = r["batch"]
            who = key(r)
            original_offer = choices[r["project"], r["earlier"]]
            planned = period != "reserve" if arm == "forward" else period != "advance"
            assert (who in base) == planned
            if not planned:
                continue
            for state, table in zip(CHECKS, (base, alt)):
                t = table[who]
                assert r["project"] == t["project"] and int(t["four"]) == int(r["rank"])
                if arm == "forward":
                    assert int(t[PRINCIPAL]) == original_offer["selected"]
                    assert int(t["eligible"]) == original_offer["eligible"]
                    assert t["grade"] == r["grade"]
                out = dict(
                    arm=arm,
                    state=state,
                    batch=period,
                    project=r["project"],
                    index=int(r["index"]),
                    earlier=who[1],
                    later=who[0],
                    grade=r["grade"],
                    point=r["origin_code"],
                    use=r["fate_code"],
                    **original_offer,
                )
                for k in (
                    "first",
                    "twenty",
                    "across",
                    "cost",
                    "tested",
                    "shared",
                    "rank",
                    "support",
                    "clue",
                ):
                    out[k] = int(r[k] or 0)
                if out["tested"]:
                    out["missing"] = 1 - int(r["direct"])
                    out["no_clue"] = 1 - int(r["generous"])
                    out["evidence_limit"] = int(r["limited"])
                out.update({k: int(t[k]) for k in FLAGS})
                out["offered"] = 1 if arm == "enriched" else original_offer["selected"]
                assert (
                    out["offered"]
                    >= out["proposed"]
                    >= out["saved"]
                    >= out["ready"]
                    >= out["raised"]
                )
                assert out["ready"] == out["saved"] * out["checked"]
                assert out["raised"] == out["repeat"] + out["fresh"]
                for k in ("fresh", "raised"):
                    hit = int(1 <= out[k + "_up"] <= 5)
                    assert hit <= max(out["first"], out[k])
                    out[k + "_hit"] = hit
                    out[k + "_delta"] = hit - out["first"]
                    out[k + "_extra"] = int(out[k] and not out["first"])
                    assert out[k + "_extra"] <= out[k + "_extra_n"]
                yield out


def summary(cases):
    def total(k):
        return sum(r[k] for r in cases)

    def count(fn):
        return sum(1 for r in cases if fn(r))

    assert len({r["later"] for r in cases}) == len(cases)
    result = dict(
        n=len(cases),
        projects=len({r["project"] for r in cases}),
        sources=len({r["earlier"] for r in cases}),
    )
    for k in (
        "before",
        "eligible",
        "selected",
        "offered",
        "checked",
        "proposed",
        "saved",
        "linked",
        "ready",
        "unknown",
        "rank_limit",
        "first",
        "twenty",
        "across",
        "raised",
        "pending",
        "fresh",
        "repeat",
        "fresh_n",
        "raised_n",
        "repeat_n",
        "fresh_extra_n",
        "raised_extra_n",
    ):
        result[k] = total(k)
    result["path_matches"] = count(lambda r: r["shared"] > 0)
    result["offered_despite_no_file"] = count(lambda r: r["offered"] and not r["linked"])
    result["scheduling"] = dict(
        Counter(
            (
                "before"
                if r["before"]
                else "other_ineligible"
                if not r["eligible"]
                else "passed_over"
            )
            if not r["offered"]
            else "no_candidate"
            if not r["proposed"]
            else "not_written"
            if not r["saved"]
            else "no_checkout"
            if not r["checked"]
            else "no_alert"
            if not r["raised"]
            else "repeat"
            if r["repeat"]
            else "fresh"
            for r in cases
        )
    )
    for k in ("fresh", "raised"):
        diff = [r[k + "_delta"] for r in cases]
        result[k + "_priority"] = dict(
            hit=total(k + "_hit"),
            gain=diff.count(1),
            loss=diff.count(-1),
            net=sum(diff),
            extra=total(k + "_extra"),
            after_support=count(lambda r: r.get("missing") and r[k + "_extra"]),
            after_clues=count(lambda r: r.get("no_clue") and r[k + "_extra"]),
            beyond_wide=count(lambda r: r[k + "_extra"] and not r["twenty"] and not r["across"]),
            first=count(lambda r: r[k + "_up"] == 1),
        )
        assert result[k + "_priority"]["hit"] == result["first"] + sum(diff)
    return result


def report(data):
    result = {}
    for arm in RUNS:
        for state in CHECKS:
            group = [r for r in data if r["arm"] == arm and r["state"] == state]
            batches = (
                ("early", "citation", "reserve") if arm == "enriched" else ("citation", "advance")
            )
            for batch in batches:
                part = [r for r in group if batch == "early" or r["batch"] == batch]
                expected = dict(early=739, citation=384, reserve=355, advance=247)
                assert len(part) == expected[batch]
                active = [r for r in part if r["tested"]]
                sets = dict(all=part, tested=active)
                for name, cond in (
                    ("gap", lambda r: r["missing"]),
                    ("strict", lambda r: r["no_clue"]),
                    ("beyond", lambda r: r["missing"] and not (r["twenty"] or r["across"])),
                    ("no_limit", lambda r: not r["evidence_limit"] and not r["rank_limit"]),
                    ("outside", lambda r: r["project"] != "django/django"),
                    ("reason", lambda r: r["point"] == "R"),
                    ("goal", lambda r: r["point"] == "G"),
                    ("sustained", lambda r: r["use"] == "S"),
                    ("qualified", lambda r: r["use"] == "Q"),
                ):
                    sets[name] = list(filter(cond, active))
                result["-".join((arm, state, batch))] = {k: summary(v) for k, v in sets.items()}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    data = list(join())
    assert len(data) == 2740
    result = report(data)
    emit_table("statement-routes", data, a.write)
    check("statement-routes.json", json.dumps(result, sort_keys=True, indent=2) + "\n", a.write)
    for label, panel in result.items():
        r = panel["gap"]
        print(
            label,
            r["n"],
            r["scheduling"],
            r["fresh_priority"]["hit"],
            r["raised_priority"]["extra"],
        )
