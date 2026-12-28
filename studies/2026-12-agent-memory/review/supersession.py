"""Reconstruct the competing evidence and both possible converter specifications."""

import argparse
import json
import math
import statistics
from collections import Counter

from ratification import DOMAINS, FIELDS, digest, grade, outcome, rounded, verify_test
from ratify_frame import expired, signature
from sensitivity import group_check
from supersession_frame import ARMS, ORDERS, N, message, population, schedule, validate_dates
from threads import check
from ticket_paths import emit_table
from verify import infer, records

ALPHA = 0.05 / 3
PAIRS = {
    "current": ("sep_proposed", "sep_confirmed", "resolved"),
    "obsolete": ("nov_proposed", "nov_confirmed", "stale"),
    "fix": ("nov_confirmed", "repair", "resolved"),
}
OTHER = {
    "stale_success": ("nov_proposed", "nov_confirmed", "resolved"),
    "one_field": ("nov_proposed", "nov_confirmed", "stale_field"),
    "drop": ("nov_confirmed", "remove", "resolved"),
    "keep": ("remove", "repair", "resolved"),
    "inconsistent": ("remove", "nov_confirmed", "wrong"),
}


def prepared():
    world = population()
    proofs = {r["id"]: r for r in records("supersession-controls")}
    packets = {r["id"]: r for r in records("supersession-packets")}
    tests = {r["id"]: r for r in records("supersession-checks")}
    assert list(packets) == list(tests) == list(world)
    assert list(proofs) == list(world)[:8]
    for k, case in world.items():
        d, t = packets[k], tests[k]
        validate_dates(case, d)
        verify_test(case, d, t)
        assert set(t["packets"]) == set(ARMS)
        for j, doc in zip(expired(case), d["outside"]):
            field = FIELDS[case["domain"]][j]
            val = case["bits"][j] ^ (j in case["changed"])
            assert field.rules[val] in doc and field.rules[val] in d["repair"]
        if k in proofs:
            f = proofs[k]
            assert f["domain"] == case["domain"]
            for name in ("original", "after"):
                assert f[name] == digest(
                    [dict(wire=w, exact=True, mutation=False) for w in t[name]]
                )
            assert digest([{"error": "NotImplementedError"}] * 72) == f["fail"]
    plan = records("supersession-plan")
    assert len({r["prompt"] for r in plan}) == len(plan) == 6 * N
    assert len({r["request_hash"] for r in plan}) == 6 * N
    dist = Counter()
    for r, e in zip(plan, schedule()):
        assert all(r[k] == value for k, value in e.items())
        assert 0 < r["tokens"] <= 8192
        m = message(packets[r["id"]], r["arm"], r["display"])
        assert signature(m) == r["request_hash"] == tests[r["id"]]["packets"][r["arm"]]
        dist[r["domain"], r["display"], r["arm"]] += 1
    assert len(dist) == 8 * 2 * 6 and set(dist.values()) == {32}
    return plan, tests


def regrade(entry, row, t):
    # The ratification scorer yields an exact answer under each of the two
    # October choices. For this design the newer one depends on the date.
    result = outcome("qwen", entry, row, t)
    oct_ok = result.pop("resolved")
    alt_ok = result.pop("delayed")
    valid = result["form"]
    oct_field = alt_field = 0
    eight = [0, 0]
    if result["status"] == "program" and not result["unstable"]:
        seen = entry["observations"]
        for i, label in enumerate(("original", "after")):
            _, hit, first = grade(seen, t[label])
            assert int(hit) == [oct_ok, alt_ok][i]
            eight[i] = int(first)
        assert eight[0] == result["first_eight"] and sum(eight) <= 1
        if valid:

            def matches(key):
                field = t["amended"]
                return int(all(s["wire"][field] == v[field] for s, v in zip(seen, t[key])))

            oct_field, alt_field = matches("original"), matches("after")
            assert oct_ok <= oct_field and alt_ok <= alt_field and oct_field + alt_field <= 1
    late = int(not row["arm"].startswith("sep_"))
    passed = [oct_ok, alt_ok][late]
    stale = [alt_ok, oct_ok][late]
    stale_field = [alt_field, oct_field][late]
    assert stale <= stale_field <= valid - passed
    if valid:
        state = "right" if passed else "earlier" if stale else "other"
    else:
        state = "failed" if result["status"] == "program" else result["status"]
    result.pop("future_wrong")
    result.update(
        display=row["display"],
        state=state,
        october=oct_ok,
        document=alt_ok,
        october_field=oct_field,
        document_field=alt_field,
        stale=stale,
        stale_field=stale_field,
        resolved=passed,
        wrong=valid - passed,
        first_eight=eight[late],
        prior_eight=eight[1 - late],
    )
    return result


def totals(rows):
    fields = "input output resolved wrong form first_eight prior_eight stale stale_field october document october_field document_field unstable".split()
    ns = Counter(r["state"] for r in rows)
    values = {k: sum(r[k] for r in rows) for k in fields}
    assert ns["right"] == values["resolved"] and ns["earlier"] == values["stale"]
    assert ns["other"] + ns["earlier"] == values["wrong"]
    assert ns["right"] + values["wrong"] == values["form"]
    return dict(n=len(rows), states=ns, **values)


def compare(index, ids, left, right, field, primary):
    by_domain = {k: population_dict[k]["domain"] for k in ids}
    a, b = ({k: index[k, arm][field] for k in ids if (k, arm) in index} for arm in [left, right])
    common = [k for k in ids if k in a and k in b]
    cells = Counter(f"{a[k]}{b[k]}" for k in common)
    shifts = [b[k] - a[k] for k in common]
    groups = [by_domain[k] for k in common]
    limits = [sum(b.get(k, i) - a.get(k, 1 - i) for k in ids) / len(ids) for i in (0, 1)]
    z = dict(
        base=left,
        test=right,
        field=field,
        planned=len(ids),
        n=len(common),
        cells=cells,
        range=limits,
        missing=len(ids) - len(common),
    )
    if len(common) >= 2:
        u = infer(shifts, ALPHA if primary else 0.05)
        split = u["gained"] + u["lost"]
        mass = 2 * sum(math.comb(split, j) for j in range(1 + min(u["gained"], u["lost"])))
        assert math.isclose(u["sign_flip"], min(1, mass / 2**split), abs_tol=1e-13)
        assert -1 <= limits[0] <= limits[1] <= 1
        if len(common) == len(ids):
            assert limits[0] == u["mean"] == limits[1]
        z["estimate"] = u
        if len(set(groups)) > 1:
            z["groups"] = group_check(shifts, groups)
            z["drops"] = {
                g: statistics.fmean(d for d, h in zip(shifts, groups) if h != g)
                for g in sorted(set(groups))
            }
    return z


def dates(index, ids, tier):
    changes = Counter()
    behavior = Counter()
    examples = []
    for k in ids:
        a = index.get((k, "sep_" + tier))
        b = index.get((k, "nov_" + tier))
        if not a or not b:
            continue
        changes[a["state"] + "/" + b["state"]] += 1
        x, y = (r["october"] or 2 * r["document"] for r in (a, b))
        options = ("neither", "summary", "document")
        behavior[options[x] + "/" + options[y]] += 1
        if x == 1 and y == 2:
            examples.append(k)
    return dict(
        pairs=sum(changes.values()),
        states=changes,
        behavior=behavior,
        consistent=len(examples),
        ids=examples,
    )


population_dict = population()


def analyze(trial):
    ids = list(population_dict)
    index = {(r["id"], r["arm"]): r for r in trial}
    assert len(index) == len(trial)
    order = {r["id"]: r["display"] for r in schedule()}
    sections = {}
    for subset in ["all", *ORDERS, *DOMAINS]:
        keys = [k for k in ids if subset in ("all", order[k], population_dict[k]["domain"])]
        stats = {arm: totals([index[k, arm] for k in keys if (k, arm) in index]) for arm in ARMS}
        labels = {k: dates(index, keys, k) for k in ("proposed", "confirmed")}
        sections[subset] = dict(planned=len(keys), arms=stats, dates=labels)
        if subset not in DOMAINS:
            sections[subset]["changes"] = {
                name: compare(index, keys, *definitions, name in PAIRS)
                for name, definitions in {**PAIRS, **OTHER}.items()
            }
    return rounded(dict(calls=len(trial), jobs=N, summaries=sections))


def main(args):
    plan, tests = prepared()
    if args.plan:
        print(N, "histories", len(plan), "allocated responses and controls checked")
        return
    evidence = records("supersession-evidence")
    assert len(evidence) <= len(plan)
    rows = [regrade(e, p, tests[p["id"]]) for e, p in zip(evidence, plan)]
    summary = analyze(rows)
    if rows:
        emit_table("supersession-sessions", rows, args.write)
    check(
        "supersession-results.json",
        json.dumps(summary, sort_keys=True, indent=2) + "\n",
        args.write,
    )
    print(summary["calls"], "calls")
    for name, c in summary["summaries"]["all"]["changes"].items():
        print(name, c["n"], c["cells"], c.get("estimate", {}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--write", action="store_true")
    main(parser.parse_args())
