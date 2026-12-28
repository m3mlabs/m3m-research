"""Join frozen temporal ratings to specific checks and full scores, including reused inputs."""

import argparse
import json
from collections import Counter
from itertools import product

from specification import judged, plan
from specification_language import CONFLICT, PHASES, SUPPORT, again, obligations, phases, read
from test_evidence import STATUS, assess, symbols
from threads import check
from ticket_paths import ARMS, emit_table
from verify import records, rows

PANELS = ("strong", "triage", "ticket")
COMPARISONS = (("summary", "archive"), ("source", "archive"), ("summary", "source"))


def derived(a):
    issue = a["request"] in SUPPORT
    early = a["early"] in SUPPORT
    late = a["late"] in SUPPORT
    timing = "request" if issue else "comments" if early else "later" if late else "uncited"
    return dict(
        timing=timing,
        prior=int(early),
        new_early=int(early and not issue),
        late_direct=int(late),
        both=int(early and late),
        challenged=int(a["early"] in CONFLICT),
        decision_any=int(a["decision"] != "-"),
        reversal=int(a["decision"] == "R"),
        conflict_only=int(a["early"] == "X"),
        firm_late=int(late and not a["late_sensitive"]),
        firm_added=int(late and not a["late_sensitive"] and not a["firm"]),
        has_thread=int(a["comments_events"] > 0),
        has_review=int(a["review_events"] > 0),
        all_phases="".join(a[p] for p in PHASES),
    )


def count(seq):
    return dict(sorted(Counter(seq).items()))


def readings():
    jobs = obligations()
    source = phases(jobs)
    fixed = list(judged())
    first = read("language", jobs, source, list(range(1, 168)))
    second = read("again", jobs, source, again(first))
    mirrors = {r["id"]: r for r in records("tickets")}
    for r in first + second:
        r.update(derived(r))
        t = fixed[r["number"] - 1]
        assert t["id"] == r["id"] and r["obligation"] == t["requirement"]
        r.update(selector=t["selector"], line=t["line"])
        g = source[r["number"]]
        r["issue"] = g["request"][0]["url"]
        r["descriptions"] = sum(e["kind"] == "pr" for e in g["late"])
        r["request_clipped"] = int(mirrors[r["id"]]["clipped"]) if r["has_thread"] else ""
        assert r["has_thread"] == int(r["id"] in mirrors)
        # A phase can cite competing and supporting sources. A late reference
        # alone is not necessarily the selection or first endorsement.
        for p in PHASES:
            lines = r[p + "_lines"].split(",") if r[p + "_lines"] else []
            addresses = {int(s.split(".")[0]) for s in lines}
            chosen = sorted(
                [e for e in g[p] if e["event"] in addresses], key=lambda x: (x["at"], x["event"])
            )
            r[p + "_first_cited"] = chosen[0]["at"] if chosen else ""
            r[p + "_origins"] = ",".join(e["kind"] for e in chosen)
    return first, second


def reading_totals(seq):
    def total(key):
        return sum(r[key] for r in seq)

    return dict(
        n=len(seq),
        projects=len({r["project"] for r in seq}),
        counts={k: count(r[k] for r in seq) for k in (*PHASES, "early", "decision", "timing")},
        **{
            k: total(k)
            for k in (
                "request_events",
                "comments_events",
                "late_events",
                "joint",
                "added",
                "descriptions",
                "review_events",
                "has_thread",
                "has_review",
                "prior",
                "new_early",
                "late_direct",
                "both",
                "challenged",
                "decision_any",
                "reversal",
                "conflict_only",
                "firm",
                "firm_late",
                "firm_added",
            )
        },
        decisions_added=sum(r["added"] * r["decision_any"] for r in seq),
        reversals_added=sum(r["added"] * r["reversal"] for r in seq),
        conflict_added=sum(r["added"] * r["conflict_only"] for r in seq),
        missing_pr=sum(not r["descriptions"] for r in seq),
        no_late=sum(not r["late_events"] for r in seq),
    )


def agreement(first, second):
    reference = {r["number"]: r for r in first}

    def compare(sample):
        table = {}
        for k in (
            *PHASES,
            "all_phases",
            "early",
            "decision",
            "prior",
            "added",
            "timing",
            "challenged",
            "decision_any",
            "reversal",
            "firm",
            "firm_added",
        ):
            pairs = [(reference[b["number"]][k], b[k], b["number"]) for b in sample]
            table[k] = dict(
                same=sum(a == b for a, b, i in pairs),
                changes=sorted(i for a, b, i in pairs if a != b),
                tab=count(f"{a}/{b}" for a, b, i in pairs),
            )
        return dict(
            n=len(sample),
            agreement=table,
            second=reading_totals(sample),
            first=reading_totals([reference[x["number"]] for x in sample]),
        )

    def priority(r):
        a = reference[r["number"]]
        return a["challenged"] or a["decision_any"]

    return dict(
        all=compare(second),
        priority=compare([a for a in second if priority(a)]),
        sampled=compare([a for a in second if not priority(a)]),
    )


def population(seq):
    projects = sorted({r["project"] for r in seq})
    counts = {
        name: reading_totals(group)
        for name, group in {
            "all": seq,
            "thread": [r for r in seq if r["has_thread"]],
            "none": [r for r in seq if not r["has_thread"]],
            "reviewed": [r for r in seq if r["has_review"]],
            "no_review": [r for r in seq if not r["has_review"]],
            "added": [r for r in seq if r["added"]],
            "early_absent": [r for r in seq if not r["prior"]],
            "decisions": [r for r in seq if r["decision_any"]],
        }.items()
    }
    for name, include in (("by", True), ("drop", False)):
        counts[name] = {
            p: reading_totals([r for r in seq if (r["project"] == p) == include]) for p in projects
        }
    return counts


def tests(job, obs, src, ctrl, r):
    # Anchor reassessment to the previously recorded, successful calibration.
    ix = job["index"]
    states = ["absent", "absent"]
    if r["patch"]:
        hashes = ("test1", "test2") if "test1" in r else ("first_hash", "repeat_hash")
        key = (r["patch"], r[hashes[0]], r[hashes[1]])
        trials = obs[key]
        states = [STATUS[symbols(t, len(src["names"]))[ix]] for t in trials]
        passes = [assess(src["roles"], ctrl["before"], t)["resolved"] for t in trials]
        assert passes == [int(r["resolved"]), int(r["second"])]
    else:
        assert r["status"] in ("invalid", "parse", "empty") and not int(r["resolved"])
    out = dict(
        patch=r["patch"],
        status=r["status"],
        reason_code=r["error"],
        absent=int(not r["patch"]),
        unclear=int(r["unclear"]),
        state1=states[0],
        state2=states[1],
        changed=int(states[0] != states[1]),
        selected=int(states[0] == "passed"),
        selected_twice=int(states == ["passed"] * 2),
        full=int(r["resolved"]),
        full_twice=int(r["double"]),
    )
    assert out["selected"] >= out["full"] and out["selected_twice"] >= out["full_twice"]
    return out


def join(seq):
    graded = {}
    for panel in PANELS:
        for r in rows(panel + "-repairs"):
            k = panel, r["id"], r["arm"]
            assert k not in graded
            graded[k] = r
    issued = {(r["id"], r["arm"]): r for r in rows("tickets-sessions")}
    refs = {r["id"]: int(r["number"]) for r in rows("thread-effects")}
    for rating, (job, src, control) in zip(seq, plan()):
        k = job["id"]
        assert k == rating["id"]
        states = {(r["patch"], r["first"], r["second"]): r["trials"] for r in src["submissions"]}
        for panel in PANELS:
            if not rating["has_thread"] and panel != "strong":
                continue
            by_arm = {}
            for arm in ARMS:
                if panel == "ticket":
                    s = issued.pop((k, arm))
                    reuse = s["reuse"]
                    assert s["model"] == "claude-opus-5-5"
                    r = graded[panel, k, reuse or arm]
                    assert s["session_hash"] == r["session"] and s["patch"] == r["patch"]
                else:
                    r = graded[panel, k, arm]
                    reuse = r["reuse"]
                    assert r["model"] == "claude-opus-5-5"
                by_arm[arm] = tests(job, states, src, control, r)
                by_arm[arm]["reuse"] = reuse
            for arm, b in by_arm.items():
                if b["reuse"]:
                    other = by_arm[b["reuse"]]
                    assert all(b[s] == other[s] for s in b if s != "reuse")
                if panel != "ticket" or not b["reuse"]:
                    graded.pop((panel, k, arm))
                yield dict(
                    panel=panel,
                    number=rating["number"],
                    id=k,
                    discussion=refs.get(k, ""),
                    project=rating["project"],
                    arm=arm,
                    targets=src["roles"].count("T"),
                    **b,
                )
    assert not graded and not issued


def inspect_scores(score, seq, detail):
    index = {(r["panel"], r["number"], r["arm"]): r for r in score}
    assert len(index) == len(score) == 3 * (167 + 2 * 114)

    def eligible(panel):
        return [r for r in seq if panel == "strong" or r["has_thread"]]

    def filter_names(r):
        f = [
            "all",
            "early" if r["prior"] else "no_early",
            r["timing"],
            "firm" if r["firm"] else "no_firm",
        ]
        f += [
            k
            for k in ("challenged", "conflict_only", "firm_added", "decision_any", "reversal")
            if r[k]
        ]
        if detail:
            f += [
                "reviewed" if r["has_review"] else "no_review",
                "thread" if r["has_thread"] else "without",
                "early_" + r["early"],
            ]
            if r["added"] and r["decision_any"]:
                f.append("chosen_later")
            if r["request_clipped"]:
                f.append("request_clipped")
            if r["project"] != "sympy/sympy":
                f.append("outside_sympy")
        return f

    for panel in PANELS:
        sub = eligible(panel)
        for group in sorted({k for r in sub for k in filter_names(r)}):
            members = [r for r in sub if group in filter_names(r)]
            cohort = [[index[panel, r["number"], arm] for r in members] for arm in ARMS]
            for test in ("selected", "full", "selected_twice", "full_twice"):
                row = dict(
                    panel=panel,
                    group=group,
                    endpoint=test,
                    n=len(members),
                    projects=len({r["project"] for r in members}),
                )
                for arm, part in zip(ARMS, cohort):
                    row[arm] = sum(r[test] for r in part)
                    for flag in ("unclear", "changed", "absent", "reuse"):
                        row[arm + "_" + flag] = sum(bool(r[flag]) for r in part)
                for x, y in COMPARISONS:
                    prefix = x + "_vs_" + y
                    changes = []
                    bounds = []
                    for a, b in zip(cohort[ARMS.index(x)], cohort[ARMS.index(y)]):
                        diff = a[test] - b[test]
                        same = a["reuse"] == y or b["reuse"] == x
                        assert not same or not diff
                        changes.append(diff)

                        def possible(r):
                            uncertain = r["unclear"] or (
                                r["changed"] and test.startswith("selected")
                            )
                            return [0, 1] if uncertain else [r[test]]

                        bounds.append(
                            [0] if same else [i - j for i, j in product(possible(a), possible(b))]
                        )
                    row[prefix + "_win"] = changes.count(1)
                    row[prefix + "_loss"] = changes.count(-1)
                    row[prefix + "_min"] = sum(map(min, bounds))
                    row[prefix + "_max"] = sum(map(max, bounds))
                yield row


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    first, second = readings()
    score = list(join(first))
    rerated = {r["number"]: r for r in second}
    alternative = [rerated.get(r["number"], r) for r in first]
    emit_table("specification-language", first, a.write)
    emit_table("specification-again", second, a.write)
    emit_table("specification-edits", score, a.write)
    out = [
        dict(labels=name, **r)
        for name, book in (("first", first), ("replace71", alternative))
        for r in inspect_scores(score, book, name == "first")
    ]
    emit_table("specification-grades", out, a.write)
    report = dict(
        first=population(first), replace71=population(alternative), repeat=agreement(first, second)
    )
    check(
        "specification-results.json", json.dumps(report, sort_keys=True, indent=2) + "\n", a.write
    )
    print(report["first"]["all"])
    print(report["repeat"]["all"]["agreement"]["prior"])


if __name__ == "__main__":
    main()
