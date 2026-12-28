"""Check eligibility, BM25 arithmetic, control ranks and all-window identities offline."""

import argparse
import json
import re
from collections import Counter

from before_frame import sha, shortlists, targets
from precedents import GROUPS, SEARCH, score
from threads import check, rows

LONG = re.compile("[a-f0-9]{64}")
COMMIT = re.compile("[a-f0-9]{40}")


def check_one(c, method, vocab, group, ticket, eligible, witness):
    report = c["queries"][method]
    terms = report["terms"]
    assert terms == sorted(set(terms)) == vocab.setdefault(method, terms)
    assert all(LONG.fullmatch(h) for h in terms)
    assert len(terms) == len(report["frequency"]) and all(
        0 <= i <= c["windows"] for i in report["frequency"]
    )
    found = report["positions"]
    assert len(found) == min(3, report["scoring"]) and 0 <= report["scoring"] <= c["documents"]
    assert len({r["source"] for r in found}) == len(found)
    ordered = [score(c, report, r, False) for r in found]
    assert ordered == sorted(ordered) and all(r[0] < 0 for r in ordered)
    for f in found:
        src = f["source"]
        if group == "discussions":
            assert int(src) in eligible
        elif group == "messages":
            assert COMMIT.fullmatch(src) and src != ticket["landing"]
        elif group == "additions":
            assert src.startswith("redacted/") or (
                COMMIT.fullmatch(src[:40]) and src[40] == ":" and src[:40] != ticket["landing"]
            )
        else:
            assert group == "checkout"
    control = report["witness"]
    assert bool(control) == (group == "discussions" and c["windows"] > 0)
    if control:
        assert control["digest"] == witness["scrubbed"] and control["chars"] == witness["chars"]
        order = score(c, report, control, True)
        n = control["position"]
        assert bool(n) == bool(control["score"])
        if n:
            assert 1 <= n <= 1 + report["scoring"]
            assert min(n, len(found) + 1) == 1 + sum(o < order for o in ordered)


def verify(cases):
    full, events, reports = targets()
    assert len(cases) == len(reports)
    for r, (ticket, eligible) in zip(cases, reports):
        assert all(r[k] == v for k, v in ticket.items())
        assert set(r["collections"]) == set(GROUPS)
        assert r["time"] < r["cut"] and r["depth"] > 0 and r["stepped"] >= 0
        assert 0 <= r["shortened"] <= r["depth"] and 0 <= r["excluded"] <= r["late_messages"]
        assert r["disordered"] >= int(r["excluded"] > 0)
        assert (r["parent"] == r["base"]) == (not r["stepped"])
        assert all(COMMIT.fullmatch(r[k]) and r[k] != ticket["landing"] for k in ("parent", "base"))
        assert all(LONG.fullmatch(r[k]) for k in ("patches", "ancestry"))
        assert set(r["queries"]) == set(SEARCH)
        assert r["queries"]["informed"] == sha(ticket["query"]) and LONG.fullmatch(
            r["queries"]["request"]
        )
        vocab = {
            "informed": sorted(sha(s) for s in set(re.findall("[a-z0-9]+", r["query"].lower())))
        }
        for group, c in r["collections"].items():
            assert 0 <= c["windows"] <= c["tokens"] and set(c["queries"]) == set(SEARCH)
            if group == "messages":
                assert c["documents"] + r["late_messages"] == r["reachable"] >= r["depth"]
            if group == "discussions":
                assert c["documents"] == len(eligible)
            for q in SEARCH:
                check_one(c, q, vocab, group, ticket, eligible, events[r["answer"] - 1])
        assert 0 < len(shortlists(r)) <= 24
    return full


def coverage(cases):
    answer = dict(
        questions=len(cases),
        tasks=len({r["task"] for r in cases}),
        projects=len({r["project"] for r in cases}),
        kinds=Counter(r["kind"] for r in cases),
        evidence=Counter(r["reported"] for r in cases),
    )
    for k in (
        "stepped",
        "disordered",
        "shortened",
        "excluded",
        "late_messages",
        "depth",
        "reachable",
    ):
        values = [r[k] for r in cases]
        answer[k] = dict(
            n=sum(bool(x) for x in values),
            min=min(values, default=None),
            max=max(values, default=None),
            sum=sum(values),
        )
    answer["same_thread_events"] = sum(len(r["same_task"]) for r in cases)
    answer["same_thread_available"] = sum(bool(r["same_task"]) for r in cases)
    answer["distinct_windows"] = sum(len(shortlists(r)) for r in cases)
    answer["candidates"] = {}
    for group in GROUPS:
        c = [x["collections"][group] for x in cases]
        counts = Counter()
        for item in c:
            counts["present"] += int(item["documents"] > 0)
            for k in ("documents", "windows", "tokens"):
                counts[k] += item[k]
            first, second = [{s["digest"] for s in item["queries"][m]["positions"]} for m in SEARCH]
            counts["overlap"] += len(first & second)
            counts["distinct"] += len(first | second)
            for m in SEARCH:
                q = item["queries"][m]
                counts[m + "_returned"] += len(q["positions"])
                counts[m + "_full"] += len(q["positions"]) == 3
                if q["witness"]:
                    n = q["witness"]["position"] or 0
                    counts[m + "_controls"] += 1
                    counts[m + "_positive"] += int(bool(n))
                    for k in (1, 3, 10, 100):
                        counts[m + f"_top{k}"] += int(0 < n <= k)
        answer["candidates"][group] = counts
    return answer


def panels(cases):
    return dict(
        all=cases,
        clear=[r for r in cases if not r["leading"]],
        leading=[r for r in cases if r["leading"]],
        same_event=[r for r in cases if r["question"] == r["answer"]],
        reverse=[r for r in cases if r["answer_lag"] < 0],
        other_projects=[r for r in cases if r["project"] != "sympy/sympy"],
        **{
            kind: [r for r in cases if r["kind"] == kind]
            for kind in ["reason", "constraint", "contract"]
        },
    )


def run(write):
    cases = rows("before-question")
    full = verify(cases)
    audit = {k: coverage(v) for k, v in panels(cases).items()}
    audit["frame"] = dict(n=len(full), outcome=Counter(r["outcome"] for r in full))
    check("before-search.json", json.dumps(audit, sort_keys=True, indent=2) + "\n", write)
    print(
        audit["all"]["questions"],
        audit["clear"]["questions"],
        audit["all"]["distinct_windows"],
        audit["all"]["candidates"]["discussions"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
