"""C. Join distinct Git histories using their checked policy- and comment-free snapshots."""

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .design import ROOT
from .effects import bundle, costs, lines_of, observed, write_summary
from .handoff import previous
from .history import digest, reasons
from .inline import SEALS, order
from .native_results import FRAME, key, metric, read
from .observe import events, normalized, routes
from .score import get, lines, project, table

PAPER = ROOT / "paper"


def inventory(root, partial):
    seals = [json.loads(x) for x in SEALS.read_text().splitlines()]
    for (c, pair), seal in zip(order(), seals, strict=True):
        assert c["id"] == seal["id"] and pair == seal["arms"]
        for arm in pair:
            path = previous(root / c["id"] / arm)
            if not path:
                if partial:
                    continue
                raise ValueError("Incomplete C")
            req = get(path / "request.json")
            assert req["model"] == "opus" and req["arm"] == arm and req["id"] == c["id"]
            assert digest([req["prompt"], req["hits"]]) == seal["prompt"]
            assert req["head"] == seal["heads"][arm] and req["seal"] == digest(seal)
            yield c, path


def monitor(c, ledger, rows):
    mark = None if ledger["submitted"] else float("inf")
    edit = next((x for x in rows if x["attempt"]), None)
    if edit:
        mark = edit["start"]
    needles = [(v, j, normalized(text)) for v in (0, 1) for j, text in enumerate(reasons(c, v))]
    out = []
    for n, r in enumerate(rows, 1):
        if r["failed"]:
            continue
        explicit, search = routes(r)
        result = "explicit" if explicit else ("search" if search else "read")
        for k, route in [("result", result), ("hook", "search_hook" if search else "read_hook")]:
            body = normalized(r[k])
            for v, j, note in needles:
                if note in body:
                    out.append(
                        dict(
                            step=n,
                            route=route,
                            version=v,
                            order=j,
                            before=r["t"] < mark if mark is not None else None,
                        )
                    )
    return out


def extract(item):
    c, path = item
    result = project(c, path)
    result["exact"] = monitor(c, result["ledger"], events(get(path / "session.json")))
    return result


def export(root, partial):
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(extract, inventory(root, partial)))
    print("Graded", len(rows), "C sessions")
    if partial:
        return
    table(PAPER / "inline-sessions.csv", (r["ledger"] for r in rows))
    table(PAPER / "inline-decisions.csv", (d for r in rows for d in r["decisions"]))
    lines(
        PAPER / "inline-delivery.jsonl",
        (
            dict(
                id=r["ledger"]["id"],
                arm=r["ledger"]["arm"],
                routes=[e["deliveries"] for e in r["receipts"]],
                exact=r["exact"],
            )
            for r in rows
        ),
    )
    lines(
        PAPER / "inline-observations.jsonl",
        (
            dict(
                id=r["ledger"]["id"],
                arm=r["ledger"]["arm"],
                observations=r["verdict"]["observations"],
            )
            for r in rows
        ),
    )


def summarize():
    sessions, _, index = read("inline-")
    paths = {key(r): r["exact"] for r in lines_of("inline-delivery")}
    seals = {s["id"]: s["heads"] for s in lines_of("same-seals")}
    ids = [c["id"] for c, _ in order()]
    assert set(index) == {(k, a) for k in ids for a in ("linked", "inline")}
    groups = [FRAME[k]["domain"] for k in ids]
    for (k, a), r in index.items():
        assert r["info"]["head"] == seals[k][a] and r["info"]["model"] == "opus"
    details = []
    result = {}
    for name in ("expired", "retained", "resolved", "fraction", "both", "superseded"):
        xy = [(metric(index[k, "linked"], name), metric(index[k, "inline"], name)) for k in ids]
        result[name] = observed(xy, 0.05, groups)
        if name == "expired":
            for k, g, (x, y) in zip(ids, groups, xy, strict=True):
                details.append(
                    dict(
                        question="C",
                        id=k,
                        domain=g,
                        measure=name,
                        treatment="linked",
                        comparator="inline",
                        identical=0,
                        treatment_score=x,
                        comparator_score=y,
                        delta=x - y,
                    )
                )
    table(PAPER / "inline-effects.csv", details)
    routes_count = {}
    for arm, ss in bundle(sessions, lambda s: s["arm"]).items():
        counts = Counter()
        for s in ss:
            k = key(s)
            for j, d in enumerate(index[k]["fields"]):
                scope = "expired" if int(d["expired"]) else "retained"
                ev = [r for r in paths[k] if r["order"] == j and r["before"]]
                approve = set(d["recent"].split("|")) & {"search", "read", "prompt"}
                seen = {e["route"] for e in ev if e["version"] == 1}
                counts[scope] += 1
                counts[scope + "_approval"] += int(bool(approve))
                counts[scope + "_current"] += int(bool(seen))
                counts[scope + "_both"] += int(bool(approve and seen))
                counts[scope + "_prior"] += int(any(e["version"] == 0 for e in ev))
                for route in seen:
                    counts[scope + "_current_" + route] += 1
        routes_count[arm] = dict(sorted(counts.items()))
    paired = [(index[k, "linked"]["info"], index[k, "inline"]["info"]) for k in ids]
    write_summary(
        "inline-results", dict(scores=result, receipts=routes_count, cost_all=costs(paired))
    )
    print(result["expired"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path)
    p.add_argument("--grade-only", action="store_true")
    a = p.parse_args()
    if a.root:
        export(a.root.resolve(), a.grade_only)
    else:
        summarize()
