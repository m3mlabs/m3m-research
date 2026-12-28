"""Did the previous tests give useful feedback on the actual candidate repairs?"""

import argparse
import json
from collections import Counter

from opening_frame import evaluation, linked
from threads import check
from ticket_paths import ARMS, emit_table

SCOPE = ("strict", "available", "opened")
PAIRS = [("summary", "archive"), ("source", "archive"), ("summary", "source")]


def pair(a, b, contrast):
    assert (a["id"], a["panel"]) == (b["id"], b["panel"])
    shared = ["number", "id", "panel", "focal", *SCOPE]
    assert all(a[key] == b[key] for key in shared)
    result = {key: a[key] for key in shared}
    result.update(
        contrast=contrast,
        first=a["arm"],
        second=b["arm"],
        change=a["change"],
        accepted1=a["resolved"],
        accepted2=b["resolved"],
        choice1=a["choice"],
        choice2=b["choice"],
        suite1=a["earlier"],
        suite2=b["earlier"],
        repeated=int(a["second"] == a["resolved"] and b["second"] == b["resolved"]),
    )
    for key in ("resolved", "choice"):
        if a[key] == b[key]:
            result[key] = "no_choice" if a[key] == "" else "same"
            continue
        yes, no = (a, b) if a[key] else (b, a)
        assert yes[key] == 1 and no[key] == 0
        p, q = yes["earlier"], no["earlier"]
        if p == q == "pass":
            state = "both_pass"
        elif p == q == "detected":
            state = "both_detected"
        elif p == "pass" and q == "detected":
            state = "separated"
        elif p == "detected" and q == "pass":
            state = "reversed"
        elif "absent" in [p, q]:
            state = "no_submission"
        else:
            state = "unclear"
        result[key] = state
    return result


def pairs(details, attempts):
    for job in details:
        for a, b in PAIRS:
            if (job, a, "") in attempts and (job, b, "") in attempts:
                yield pair(attempts[job, a, ""], attempts[job, b, ""], a + "_" + b)
    for (k, side, change), r in sorted(attempts.items()):
        if change:
            yield pair(r, attempts[k, side, ""], "diagnostic")


def census(what, details, attempts, comparisons):
    keep = {k for k, v in details.items() if (what == "all" or v[what])}
    groups = {k: r for k, r in attempts.items() if k[0] in keep}
    stats = dict(
        jobs=len(keep),
        choices=sum(details[k]["focal"] for k in keep),
        correct_controls=sum(details[k]["reference"] == "pass" for k in keep),
        opening=Counter(details[k]["opening"] for k in keep),
        reference=Counter(details[k]["reference"] for k in keep),
        lost_accepted=sum(details[k]["tested"] - details[k]["same"] for k in keep),
        earlier_tests=sum(details[k]["tested"] for k in keep),
        incomplete=sum(details[k]["found"] != details[k]["files"] for k in keep),
        assignments=len(groups),
        submitted=sum(bool(r["variant"]) for r in groups.values()),
        edits=len({(r["id"], r["variant"]) for r in groups.values() if r["variant"]}),
        changed=sum(r.get("differ", 0) for r in groups.values()),
        names=Counter(r["original_name"] for r in groups.values() if r["focal"]),
        states=Counter(r["earlier"] for r in groups.values()),
        arms={},
        comparisons={},
    )
    for arm in (*ARMS, "diagnostic"):
        selected = [
            r for r in groups.values() if ("diagnostic" if r["change"] else r["arm"]) == arm
        ]
        stats["arms"][arm] = Counter(f"{r['resolved']}/{r['earlier']}" for r in selected)
    for name in sorted({r["contrast"] for r in comparisons}):
        hit = [r for r in comparisons if r["contrast"] == name and r["id"] in keep]
        stats["comparisons"][name] = dict(
            n=len(hit),
            jobs=len({r["id"] for r in hit}),
            held=sum(r["repeated"] for r in hit),
            tests=Counter(r["resolved"] for r in hit),
            accepted_first=Counter(r["resolved"] for r in hit if r["accepted1"] > r["accepted2"]),
            accepted_second=Counter(r["resolved"] for r in hit if r["accepted1"] < r["accepted2"]),
            choices=Counter(r["choice"] for r in hit if r["focal"]),
            among_choices=Counter(r["resolved"] for r in hit if r["focal"]),
        )
    return stats


def run(name, write):
    details, assignments, receipts = linked(name)
    pairings = list(pairs(details, assignments))
    # A repeated selector is compared only within the same job, including across panels.
    if name == "ticket":
        shared, _, earlier = linked("triage")
        assert all(
            {k: v for k, v in details[j].items() if k != "panel"}
            == {k: v for k, v in shared[j].items() if k != "panel"}
            for j in details
        )
        same = {key for key in receipts if key in earlier}
        assert len(same) >= 228
        assert all(receipts[v] == earlier[v] for v in same)
    else:
        assert len(pairings) == 114 * 3 + 23
        same = set()
    stats = dict(
        inputs=len(receipts),
        shared=len(same),
        repeats=sum(a != b for a, b in receipts.values()),
        uncertain=Counter(name for a, b in receipts.values() for _, name, _ in (a, b) if name),
        labels=sum(len(states) for a, b in receipts.values() for _, __, states in (a, b)),
    )
    for what in ("all", *SCOPE):
        d = census(what, details, assignments, pairings)
        stats[what] = d
        print(
            name,
            what,
            d["jobs"],
            "initially green",
            d["opening"]["pass"],
            "both",
            d["correct_controls"],
        )
        if what == "strict":
            for p, x in d["comparisons"].items():
                print(p, x["tests"], x["choices"])
    emit_table(f"opening-{name}-edits", [assignments[k] for k in sorted(assignments)], write)
    emit_table(f"opening-{name}-pairs", pairings, write)
    check(
        "opening-" + name + "-results.json",
        json.dumps(stats, sort_keys=True, indent=2) + "\n",
        write,
    )


def self_test():
    def group(s, t=None):
        return [{"exit": int("f" in q), "error": "", "states": q} for q in (s, t or s)]

    from opening_frame import EMPTY

    a = {
        EMPTY: group("pps-"),
        "solution": group("ppsp"),
        "fails": group("fpp-"),
        "missing": group("p-s-"),
        "flaky": group("fpp-", "ppp-"),
        "new": group("ppf-"),
    }
    info, obs = evaluation(a, "solution", True)
    assert info["strict"] and info["same"] == info["tested"] == 2
    assert obs["solution"]["earlier"] == "pass" and obs["fails"]["earlier"] == "detected"
    for k in ("missing", "flaky", "new"):
        assert obs[k]["earlier"] == "unclear"
    assert not evaluation(a, "solution", False)[0]["strict"]
    assert not evaluation(a, "fails", True)[0]["available"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--test", action="store_true")
    p.add_argument("--only", choices=["triage", "ticket"])
    args = p.parse_args()
    self_test()
    if not args.test:
        for study in [args.only] if args.only else ["triage", "ticket"]:
            run(study, args.write)
