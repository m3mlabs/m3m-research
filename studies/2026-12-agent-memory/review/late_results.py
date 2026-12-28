"""Compare candidate recognition after deferring curation, keeping the original query hidden from early writers."""

import argparse
import json
import math
from collections import Counter

from late_check import emit
from ratification import rounded
from slate_checks import table, validate
from slate_rank import conditional, order_of
from slate_results import METHODS, PERIODS, cases, contrast, summary
from slate_support import ratings
from threads import check
from verify import records


def rank(row, menu, reads):
    k = row["id"]
    result = {
        name: row[name]
        for name in ("id", "period", "project", "older", "git", "note", "source", "both", "excerpt")
    }
    if not row["git"]:
        assert row["older"] not in menu
        return dict(result, late=0)
    assert row["older"] in menu
    if (k, "note1") not in reads:
        return dict(result, late=None)
    pair = [reads[k, "note" + digit] for digit in "01"]
    positions, scores = order_of(menu, *pair)
    choice = positions[0]
    result.update(
        late=positions.index(row["older"]) + 1,
        late_selection=choice,
        late_tie=int(list(scores.values()).count(max(scores.values())) > 1),
    )
    for i, item in enumerate(pair):
        display = order_of(menu, item)[0]
        result["late_rank" + str(i)] = display.index(row["older"]) + 1
        result["late_top" + str(i)] = display[0]
        result["late_mass" + str(i)] = round(conditional(item["result"])[0], 9)
    return result


def describe(rows, groups=False):
    valid = [r for r in rows if r["late"] is not None]
    pending = [r for r in rows if r["late"] is None]
    out = dict(
        n=len(rows),
        usable=len(valid),
        missing=len(pending),
        projects=len({r["project"] for r in rows}),
    )
    if not rows:
        return out
    net = sum((r["late"] == 1) - (r["note"] == 1) for r in valid)
    before = sum(r["note"] == 1 for r in pending)
    out["range"] = [(net - before) / len(rows), (net + len(pending) - before) / len(rows)]
    out["available"] = {a: sum(r[a] == 1 for r in rows) for a in METHODS}
    if not valid:
        return out
    out["methods"] = {a: summary(valid, a) for a in [*METHODS, "late"]}
    landed = [r for r in valid if r["git"]]
    out["instability"] = sum(r["late_top0"] != r["late_top1"] for r in landed)
    out["ties"] = sum(r["late_tie"] for r in landed)
    out["low_mass"] = sum(r["late_mass" + i] < 0.5 for r in landed for i in "01")
    if len(valid) < 2:
        return out
    main = contrast(valid, "note", "late", 0.05, groups and len({r["project"] for r in valid}) > 1)
    assert main["after"] - main["before"] == net
    u, v = main["gained"], main["lost"]
    exact = min(1, 2 * sum(math.comb(u + v, i) for i in range(min(u, v) + 1)) / 2 ** (u + v))
    assert abs(exact - main["sign_flip"]) < 1e-12
    out["comparison"] = main
    out["other"] = {
        arm: {key: z[key] for key in ("mean", "gained", "lost", "tied", "lower", "upper")}
        for arm in METHODS
        if arm != "note"
        for z in [contrast(valid, arm, "late", 0.05)]
    }
    return out


def subsets(rows):
    touched = [r for r in rows if r["git"]]
    first = {}
    for r in sorted(rows, key=lambda r: r["pos"]):
        first.setdefault((r["project"], r["older"]), r)
    out = dict(
        all=describe(rows, True),
        landed=describe(touched, True),
        once=describe(list(first.values())),
        other=describe([r for r in rows if r["project"] != "django/django"]),
    )
    for name, pick in [
        ("sustained", lambda r: r["fate"] == "S"),
        ("qualified", lambda r: r["fate"] == "Q"),
        ("past_point", lambda r: r["fate"] in ("S", "Q")),
        ("hidden", lambda r: not r.get("identifier", 0)),
        ("separate", lambda r: r["shared"] == 0),
        (
            "visible",
            lambda r: r["git"] and not any(r[k] for k in ("message_cut", "patch_cut", "query_cut")),
        ),
    ]:
        out[name] = describe([r for r in rows if pick(r)])
    return out


def costs(w, r, earlier, initial):
    known = {t["id"]: t for t in earlier}
    repeated = Counter(t["head"] for t in w)
    completed = {t["id"] for t in r if t["copy"] == "1"}
    current = [t for t in w if t["id"] in completed]
    common = {t["head"] for t in current}
    assert len(current) == 5 * len(completed)

    def token(group):
        return {field: sum(q[field] for q in group) for field in ("input", "output")}

    def input_(calls, arm, which):
        return sum(
            t["input"]
            for t in calls
            if t["id"] in completed and t["copy"] == which and t["arm"] == arm
        )

    bill = {}
    for method in METHODS[1:]:
        bill[method] = dict(
            first=input_(initial, method, "0"), reverse=input_(initial, method, "1")
        )
    bill["late"] = dict(first=input_(r, "read", "0"), reverse=input_(r, "read", "1"))
    return dict(
        calls=dict(late_writer=len(w), late_reader=len(r)),
        actual=token(w + r),
        late_repeats=sum(t["input"] for t in r if t["copy"] == "repeat"),
        measured=len(completed),
        candidate_uses=len(current),
        distinct=len(common),
        authors=token(current),
        prior=token([known[k] for k in common]),
        prior_per_use=token([known[t["head"]] for t in current]),
        readers=bill,
        recurring=sum(n > 1 for n in repeated.values()),
        capped=sum(t["finish"] == "token_cap" for t in w),
        cut=sum(t["cut"] for t in w),
        empty=sum(not t["visible"] for t in w),
        identical=sum(t["same"] for t in w),
        echo={
            k: dict(any=sum(t[k] > 0 for t in w), total=sum(t[k] for t in w))
            for k in ("echo", "prior_echo", "both")
        },
    )


def test():
    menu = list("abcde")
    case = dict(
        id="0", older="e", period="past", project="a", git=5, note=1, source=1, both=1, excerpt=1
    )
    missing = rank(case, menu, {})
    assert missing["late"] is None

    def fake(order):
        v = [0.8 if x == "e" else 0.03 for x in order]
        return dict(meta=dict(order=order), result=dict(logits=list(map(math.log, v)), p=v))

    right = rank(case, menu, {("0", "note0"): fake(menu), ("0", "note1"): fake(menu[::-1])})
    assert right["late"] == right["late_rank0"] == right["late_rank1"] == 1
    miss = dict(case, id="2", older="f", git=0, note=0, source=0, both=0, excerpt=0)
    lost = rank(miss, menu, {})
    assert describe([missing, lost, dict(missing, note=0)])["range"] == [-1 / 3, 1 / 3]
    assert describe([lost, dict(lost, project="b")], True)["comparison"]["sign_flip"] == 1


def analyze(write, original=False):
    w, r, late, repeat = emit(write, original=original)
    reads, old, first, _ = validate()
    slate = list(cases(reads, ratings()[2]))
    menus = {s["id"]: [c["head"] for c in s["candidates"]] for s in records("slates")}
    chosen = [rank(t, menus[t["id"]], late) for t in slate]
    if not original:
        table("late-choices", chosen, write)
    results = [dict(x, **y) for x, y in zip(slate, chosen)]
    assert len(results) == 986 and sum(bool(t["git"]) for t in results) == 606
    details = {period: subsets([v for v in results if v["period"] == period]) for period in PERIODS}
    details.update(costs=costs(w, r, old, first), repeated=repeat)
    return details


def run(write):
    details = analyze(write)
    check("late-results.json", json.dumps(rounded(details), sort_keys=True, indent=2) + "\n", write)
    for p in PERIODS:
        main = details[p]["all"]
        print(p, main["usable"], "range", main["range"])
        if "comparison" in main:
            m = main["comparison"]
            print("old new gains losses", *[m[k] for k in ("before", "after", "gained", "lost")])
    print(details["costs"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--test", action="store_true")
    a = p.parse_args()
    test()
    if not a.test:
        run(a.write)
