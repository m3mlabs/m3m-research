"""Derive registered A, H and S results exclusively from published session and field records."""

import argparse
from collections import Counter
from statistics import mean

from .design import FAMILY_ALPHA, plan
from .effects import DEST, bundle, costs, data, lines_of, observed, operational, write_summary
from .history import versions
from .judge import evaluate
from .score import table

ARCHIVE = {"prompt", "search", "read"}
MEM = {"explicit", "search_hook", "read_hook"}
FRAME = {c["id"]: c for c in plan()}


def key(x):
    return x["id"], x["arm"]


def read(prefix):
    sessions = data(prefix + "sessions")
    decisions = data(prefix + "decisions")
    observations = lines_of(prefix + "observations")
    delivery = lines_of(prefix + "delivery")
    book = {key(s): s for s in sessions}
    rows = bundle(decisions, key)
    obs = {key(o): o["observations"] for o in observations}
    events = {key(o): o["routes"] for o in delivery}
    assert set(book) == set(rows) == set(obs) == set(events)
    assert len(book) == len(sessions) == len(observations) == len(delivery)
    out = {}
    for k, s in book.items():
        c = FRAME[k[0]]
        critique = evaluate(c, obs[k])
        fields = sorted(rows[k], key=lambda r: int(r["order"]))
        assert [int(f["order"]) for f in fields] == list(range(6))
        assert [int(f["old"]) for f in fields] == versions(c)[0]
        assert [int(f["latest"]) for f in fields] == versions(c)[1]
        assert [int(f["correct"]) for f in fields] == critique["correct"]
        assert [int(f["observed"]) if f["observed"] else None for f in fields] == critique["policy"]
        assert int(s["correct"]) == sum(critique["correct"])
        assert int(s["resolved"]) == critique["resolved"] and int(s["form"]) == critique["form"]
        assert c["domain"] == s["domain"] and int(s["lapse"]) == c["lapse"]
        for i, (d, receipts) in enumerate(zip(fields, events[k], strict=True)):
            yes = c["levels"][i] == "handover" and c["lapse"]
            assert d["model"] == s["model"] and d["tier"] == c["levels"][i]
            assert int(d["expired"]) == yes and int(d["revised"]) == (i in c["changed"])
            early = [e for e in receipts if e["before"]]
            for v, name in enumerate(["prior", "recent"]):
                seen = {e["route"] for e in early if e["version"] == v}
                assert set(filter(None, d[name].split("|"))) == seen
                assert seen <= (MEM | ARCHIVE)
            d["observed_latest"] = int(any(e["version"] for e in receipts))
        out[k] = dict(info=s, fields=fields)
    return sessions, decisions, out


def include(f, measure):
    return {
        "fraction": True,
        "revised": f["revised"] == "1",
        "unchanged": f["revised"] == "0",
        "expired": f["expired"] == "1",
        "retained": f["expired"] == "0",
        "retained_revised": f["expired"] == "0" and f["revised"] == "1",
        "expired_revised": f["expired"] == "1" and f["revised"] == "1",
        "expired_unchanged": f["expired"] == "1" and f["revised"] == "0",
        "live": f["tier"] == "live",
        "legacy": f["tier"] == "legacy",
        "handover": f["tier"] == "handover",
    }[measure]


def metric(session, measure):
    if session is None:
        return None
    if measure == "resolved":
        return int(session["info"]["resolved"])
    if measure == "both":
        return int(metric(session, "expired") == 1)
    if measure == "superseded":
        changed = [f for f in session["fields"] if f["revised"] == "1"]
        return mean(int(r["observed"] == r["old"]) for r in changed)
    vals = [int(f["correct"]) for f in session["fields"] if include(f, measure)]
    return mean(vals)


def both(x, y):
    return "both" if x and y else "memory" if x else "archive" if y else "neither"


def breakdown(fields):
    out = Counter()
    for r in fields:
        routes = set(filter(None, r["recent"].split("|")))
        out["n"] += 1
        out["correct"] += int(r["correct"])
        out["old_wrong"] += int(r["old"] != r["latest"] and r["observed"] == r["old"])
        out["neither_policy"] += int(not r["observed"])
        out["latest_any_time"] += r["observed_latest"]
        out["earlier_before"] += int(bool(r["prior"]))
        out["latest_before"] += int(bool(routes))
        out["search_any"] += int(bool(routes & {"search", "search_hook"}))
        for rt in routes:
            out["pre_" + rt] += 1
        what = both(routes & MEM, routes & ARCHIVE)
        out[what] += 1
        out[what + "_correct"] += int(r["correct"])
        out["first_" + (r["first"] or "none")] += 1
    assert out["n"] == sum(out[k] for k in ("both", "memory", "archive", "neither"))
    return dict(out)


def receipts(rows):
    splits = {
        "all": lambda d: "all",
        "field": lambda d: "expired" if d["expired"] == "1" else "retained",
        "model": lambda d: d["model"],
        "tier": lambda d: "expired" if d["expired"] == "1" else d["tier"],
        "revised": lambda d: d["revised"],
    }
    return {
        name: {k: breakdown(v) for k, v in bundle(rows, method).items()}
        for name, method in splits.items()
    }


def casebook(index, ids, name, a, b, metric_name, alpha, extra=(), identical=frozenset()):
    assert len(ids) == len(set(ids)) and len(ids) > 1
    comparisons = []
    positions = []
    for k in ids:
        x, y = (index.get((k, v)) for v in (a, b))
        if k in identical:
            assert x is None and y is None
        else:
            assert x and y and x["info"]["head"] == y["info"]["head"]
            assert x["info"]["model"] == y["info"]["model"]
        comparisons.append((x, y))
        positions.append(FRAME[k]["domain"])

    def pairs(label):
        return [(metric(x, label), metric(y, label)) for x, y in comparisons]

    primary = pairs(metric_name)
    results = observed(primary, alpha, positions)
    secondary = {
        label: observed(pairs(label), 0.05, positions) for label in extra if label != metric_name
    }
    diffs = [0.0 if x is None else x - y for x, y in primary]
    detail = [
        dict(
            question=name,
            id=k,
            domain=g,
            measure=metric_name,
            treatment=a,
            comparator=b,
            identical=int(k in identical),
            treatment_score=x,
            comparator_score=y,
            delta=d,
        )
        for k, g, (x, y), d in zip(ids, positions, primary, diffs, strict=True)
    ]
    splits = {
        "domain": positions,
        "block": [FRAME[k]["block"] for k in ids],
        "lapse": [int(FRAME[k]["lapse"]) for k in ids],
    }
    if not identical:
        splits.update(model=[x["info"]["model"] for x, y in comparisons])
    if a == "current" and b in ("archive", "old"):
        splits.update(
            order=[int(FRAME[k]["arms"].index(a) < FRAME[k]["arms"].index(b)) for k in ids]
        )
    descriptive = {}
    for axis, groups in splits.items():
        if len(set(groups)) < 2:
            continue
        sub = {}
        for keyname, choices in bundle(
            list(zip(primary, groups, strict=True)), lambda r: r[1]
        ).items():
            if len(choices) > 1:
                sub[str(keyname)] = observed([p for p, _ in choices], 0.05)
        descriptive[axis] = sub
    raw = [(x and x["info"], y and y["info"]) for x, y in comparisons]
    cost = {
        k: costs(v)
        for k, v in bundle([r for r in raw if r[0]], lambda r: r[0]["model"]).items()
        if len(v) > 1
    }
    return dict(
        measure=metric_name,
        treatment=a,
        comparator=b,
        primary=results,
        secondary=secondary,
        subgroups=descriptive,
        cost_all=costs(raw, len(identical)),
        cost_observed_by_model=cost,
    ), detail


def questions(panel, index):
    all_ids = list(FRAME)
    full = [k for k in all_ids if not FRAME[k]["lapse"]]
    expired = [k for k in all_ids if FRAME[k]["lapse"]]
    upkeep = [k for k in all_ids if "old" in FRAME[k]["arms"]]
    extras = (
        "fraction",
        "resolved",
        "revised",
        "unchanged",
        "superseded",
        "live",
        "legacy",
        "handover",
    )
    with_gap = extras + (
        "expired",
        "both",
        "retained",
        "retained_revised",
        "expired_revised",
        "expired_unchanged",
    )
    if panel == "contracts":
        assert set(index) == {(k, a) for k, c in FRAME.items() for a in c["arms"]}
        yield full, "A1", "current", "archive", "fraction", FAMILY_ALPHA, extras
        yield expired, "A2", "current", "archive", "expired", FAMILY_ALPHA, with_gap
        yield upkeep, "B", "current", "old", "revised", FAMILY_ALPHA, extras
        for pop, label in [(full, "full"), (expired, "gap")]:
            botharms = [k for k in pop if k in upkeep]
            for a, b in [("old", "archive"), ("current", "old"), ("current", "archive")]:
                yield (
                    botharms,
                    f"{label}_{a}_{b}",
                    a,
                    b,
                    "revised",
                    0.05,
                    (extras if label == "full" else with_gap),
                )
    elif panel == "joined":
        ids = [k for k in full if FRAME[k]["model"] == "opus"]
        assert set(index) == {(k, a) for k in ids for a in ["current", "joined"]}
        yield ids, "S", "current", "joined", "fraction", 0.05, extras
    else:
        roster = data("handoff-pairs")
        assert len(roster) == 128
        for start, label, primary in [("capture", "H1", "expired"), ("upkeep", "H2", "revised")]:
            cases = [r for r in roster if r["start"] == start]
            assert len(cases) == len(expired) and {r["id"] for r in cases} == set(expired)
            same = {r["id"] for r in cases if int(r["identical"])}
            yield (
                expired,
                label,
                start + "_carry",
                start + "_bypass",
                primary,
                0.025,
                with_gap,
                same,
            )


def main(panel):
    prefix = "" if panel == "contracts" else panel + "-"
    sessions, decisions, index = read(prefix)
    stats = {}
    effects = []
    for args in questions(panel, index):
        name = args[1]
        stats[name], rows = casebook(index, *args)
        effects.extend(rows)
        m = stats[name]["primary"]
        print(name, m["n"], *(round(m[k], 5) for k in ("mean", "lower", "upper", "sign_flip")))
    ops = {
        k: operational(v)
        for k, v in bundle(sessions, lambda s: s["arm"] + "/" + s["model"]).items()
    }
    views = {arm: receipts(rows) for arm, rows in bundle(decisions, lambda s: s["arm"]).items()}
    table(DEST / (panel + "-effects.csv"), effects)
    write_summary(panel + "-results", dict(comparisons=stats, operations=ops, receipts=views))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", choices=["contracts", "handoff", "joined"])
    main(p.parse_args().panel)
