"""Separate a blank return, order, a decision register and a quiet search client."""

import argparse
import json
from collections import Counter
from itertools import product
from statistics import fmean

from local_window import original_count
from quiet_frame import ARMS, PREVIOUS, REPEATS, SIZE, allocation, choose
from ratification import rounded
from receipt_frame import ARMS as EARLY
from receipt_frame import ORDERS, N, population
from receipts import distribution, paired
from sensitivity import group_check
from threads import check
from verify import PAPER, infer, rows

PRIMARY = {
    "beyond": ("plain_focus", "combined"),
    "silence": ("empty_last", "quiet"),
    "advice": ("preserve", "index_preserve"),
    "worklog": ("obsolete", "index_obsolete"),
}
SECONDARY = {
    "definitions": ("quiet", "plain"),
    "scope": ("plain", "plain_focus"),
    "with_archive": ("plain", "combined"),
    "with_quiet": ("quiet", "combined"),
    "copy": ("filter", "filter_copy"),
    "remove_earlier": ("copy", "filter_copy"),
    "prompt_order": ("empty_first", "empty_last"),
    "record_order": ("note_first", "note_last"),
    "note_leads": ("empty_first", "note_first"),
    "note_follows": ("empty_last", "note_last"),
    "first_vs_plain": ("plain_focus", "note_first"),
    "last_vs_plain": ("plain_focus", "note_last"),
    "explicit_first": ("empty_first", "quiet"),
    "remove_pair": ("empty_last", "plain"),
    "old_wording": ("archive", "current"),
}
ORDERED = {
    ("archive", ORDERS[0]): "empty_last",
    ("archive", ORDERS[1]): "empty_first",
    ("current", ORDERS[0]): "note_last",
    ("current", ORDERS[1]): "note_first",
}
VARIABLES = (
    "resolved",
    "hold",
    "wrong",
    "old",
    "older_field",
    "current_field",
    "delivered",
    "either",
    "unusable",
    "input",
    "output",
)
NUMERIC = set(VARIABLES) | {"block", "first_eight", "unstable", "risk1", "risk5"}
TERMS = {"combined": ("note_first", "note_last")}
DOMAINS = {k: q["domain"] for k, q in population().items()}


def inventory(original=False):
    jobs = rows("receipts-sessions")
    for s, w in zip(jobs, rows("receipts-wire")):
        assert (s["id"], s["arm"], s["resolved"]) == (w["id"], w["arm"], w["strict"])
        s.update(either=w["either"], block=w["includes_block"])
    assert len(jobs) == len(EARLY) * N
    later = rows("quiet-sessions") if (PAPER / "quiet-sessions.csv").exists() else []
    if original:
        later = later[: original_count("quiet", len(later))]
    assert len(later) <= SIZE
    for r, q in zip(later, allocation()):
        assert all(r[k] == str(v) for k, v in q.items())
    cells = {}
    for s in jobs + later:
        k, arm = s["id"], s["arm"]
        assert DOMAINS[k] == s["domain"]
        s["unusable"] = int(s["state"] not in ("hold", "right", "earlier", "other"))
        s.update({a: int(s[a]) for a in NUMERIC})
        assert sum(s[a] for a in ("resolved", "hold", "wrong", "unusable")) == 1
        assert s["resolved"] <= s["either"] <= s["delivered"]
        assert (k, arm) not in cells
        cells[k, arm] = s
        raw = arm.removeprefix("other_")
        if raw in ("archive", "current"):
            tag = ORDERED[raw, s["display"]]
            assert (k, tag) not in cells
            cells[k, tag] = s
    return cells, len(later)


def repeat(index, cases, a):
    ids = sorted(choose() & set(cases))
    pairs = [(index[k, a], index[k, "again_" + a]) for k in ids if (k, "again_" + a) in index]
    for x, y in pairs:
        for v in ("request_hash", "input", "domain", "block", "display", "seed"):
            assert x[v] == y[v]
        if x["response"] == y["response"] and x["finish"] == y["finish"]:
            assert all(x[v] == y[v] for v in ("code", "state", *VARIABLES[:-2]))
    return dict(
        planned=len(ids),
        n=len(pairs),
        equal={
            v: sum(x[v] == y[v] for x, y in pairs)
            for v in ("response", "code", "finish", "resolved", "hold", "wrong", "old")
        },
        changes=Counter(x["state"] + "/" + y["state"] for x, y in pairs),
    )


def matched(index, cases, a, b, primary, detail):
    left = TERMS.get(a, (a,))
    right = TERMS.get(b, (b,))
    assert set(left).isdisjoint(right)

    def group(k, names, default=None, v="resolved"):
        return fmean(index.get((k, name), {}).get(v, default) for name in names)

    def change(k, v):
        return group(k, right, v=v) - group(k, left, v=v)

    common = [k for k in cases if all((k, x) in index for x in left + right)]
    values = [change(k, "resolved") for k in common]
    limits = [fmean(group(k, right, w) - group(k, left, 1 - w) for k in cases) for w in (0, 1)]
    out = dict(
        left=a, right=b, paired=len(values), unpaired=len(cases) - len(values), bounds=limits
    )
    if not values:
        return out
    alpha = 0.0125 if primary else 0.05
    out["estimate"] = infer(values, alpha) if len(values) > 1 else dict(n=1, mean=values[0])
    if len(common) == len(cases):
        assert limits[0] == limits[1] == out["estimate"]["mean"]
    out["left_pass"] = sum(group(k, left) for k in common)
    out["right_pass"] = sum(group(k, right) for k in common)
    if not detail:
        return out
    groups = [DOMAINS[k] for k in common]
    if len(set(groups)) > 1:
        out["groups"] = group_check(values, groups)
    out["other"] = {
        v: dict(mean=fmean(change(k, v) for k in common), total=sum(change(k, v) for k in common))
        for v in VARIABLES[1:]
    }
    out["differences"] = Counter(str(t) for t in values)
    out["moves"] = {
        x + "/" + y: Counter(index[k, x]["state"] + "/" + index[k, y]["state"] for k in common)
        for x, y in product(left, right)
    }
    return out


def interaction(index, cases):
    terms = ("note_last", "empty_last", "note_first", "empty_first")
    keys = [k for k in cases if all((k, a) in index for a in terms)]
    series = [sum(w * index[k, a]["resolved"] for w, a in zip((1, -1, -1, 1), terms)) for k in keys]
    return dict(estimate=paired(series, 0.05, 2), effects=Counter(map(str, series)))


def group(index, cases, detail):
    results = {}
    for a in (*EARLY, *ARMS, *ORDERED.values()):
        cells = [index[k, a] for k in cases if (k, a) in index]
        results[a] = dict(**distribution(cells), either=sum(s["either"] for s in cells))
    contrasts = {
        name: matched(index, cases, a, b, name in PRIMARY and detail, detail)
        for name, (a, b) in {**PRIMARY, **SECONDARY}.items()
    }
    return dict(
        n=len(cases),
        arms=results,
        differences=contrasts,
        repeat={a: repeat(index, cases, a) for a in ("archive", "current")},
        interaction=interaction(index, cases),
    )


def analyze(index, n):
    strata = {}
    for k, d in DOMAINS.items():
        block = index[k, "archive"]["block"]
        assert all(
            index[k, a]["block"] == block for a in (*EARLY, *ARMS, *REPEATS) if (k, a) in index
        )
        for name in ("all", PREVIOUS[k], d, "block" if block else "without_block"):
            strata.setdefault(name, []).append(k)
    return rounded(
        dict(
            scheduled=SIZE,
            calls=n,
            groups={k: group(index, c, k == "all") for k, c in strata.items()},
        )
    )


def test():
    keys = list(DOMAINS)[:4]

    def cell(v):
        return dict(resolved=v)

    index = {(x, "plain_focus"): cell(0) for x in keys}
    for k in keys:
        index[k, "note_first"] = cell(1)

    def compare():
        return matched(index, keys, "plain_focus", "combined", True, False)

    assert compare()["bounds"] == [0.5, 1] and compare()["unpaired"] == 4
    index[keys[0], "note_last"] = cell(0)
    assert compare()["estimate"]["mean"] == 0.5 and compare()["bounds"] == [0.5, 0.875]
    for k in keys[1:]:
        index[k, "note_last"] = cell(1)
    index[keys[-1], "plain_focus"] = cell(1)
    result = compare()["estimate"]
    assert result["mean"] == 0.625 and result["gained"] == 3 and result["tied"] == 1
    assert result["sign_flip"] == 0.25
    mixed = [-1, 0.5, 1, 0, -0.5, 0.5, 1]
    brute = [abs(sum(x * y for x, y in zip(mixed, b))) for b in product((-1, 1), repeat=len(mixed))]
    assert infer(mixed, 0.0125)["sign_flip"] == fmean(x >= abs(sum(mixed)) for x in brute)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    test()
    res = analyze(*inventory())
    check("quiet-results.json", json.dumps(res, indent=2, sort_keys=True) + "\n", a.write)
    print(res["calls"], "calls of", res["scheduled"])
    for k in PRIMARY:
        c = res["groups"]["all"]["differences"][k]
        print(k, c["bounds"], c.get("estimate"))
