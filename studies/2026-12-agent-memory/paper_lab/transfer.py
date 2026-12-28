"""Restore the paired design for H and S, including all identical-store shortcuts."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from native_lab.evidence import clean, records

from .collect import write
from .design import ROOT, plan
from .handoff import previous, queue, unchanged
from .join import order
from .judge import grade
from .observe import events, normalized, routes
from .score import get, integrity, lines, project, table
from .workscore import refmark, span


def text_receipts(path, active):
    data = get(path / "session.json")
    rows = events(data)
    edit = next((x for x in rows if x["attempt"]), None)
    mark = edit["start"] if edit else float("inf")
    returns = []
    for i, e in enumerate(rows, 1):
        if e["failed"]:
            continue
        explicit, search = routes(e)
        for route, body in (
            ("explicit", e["result"] if explicit else ""),
            ("search_hook" if search else "read_hook", e["hook"]),
        ):
            if not body:
                continue
            text = normalized(body)
            for key, reason in active.items():
                if reason and normalized(reason) in text:
                    returns.append(
                        dict(
                            key=key,
                            step=i,
                            route=route,
                            before=e["t"] < mark if mark is not None else None,
                        )
                    )
    return returns


def H(base, partial):
    for item in queue():
        for start in item["writers"]:
            root = base / item["id"]
            earlier = previous(root / start)
            if not earlier:
                if partial:
                    continue
                raise ValueError("Missing writer")
            identical = unchanged(earlier)
            both = []
            for arm in item["readers"][start]:
                path = previous(root / (start + "_" + arm))
                if path:
                    both.append(path)
            if identical:
                if both or not partial and not (earlier / "identical.json").exists():
                    raise ValueError("Incorrect treatment of identical states")
            elif not partial and len(both) != 2:
                raise ValueError("Missing H pair")
            yield item["id"], start, identical, both


def S(base, partial):
    for item in order():
        both = []
        for arm in item["arms"]:
            path = previous(base / item["id"] / arm)
            if path:
                both.append(path)
        if not partial and len(both) != 2:
            raise ValueError("Missing S pair")
        yield item["id"], "join", False, both


def project_pair(c, path, start, root, partial):
    if partial:
        integrity(path)
        if not (path / "grade.json").exists():
            write(path / "grade.json", grade(c, get(path / "source.json")))
        return
    attempt = get(path / "request.json")
    r = project(c, path)
    if start == "join":
        if attempt["arm"] != path.parent.name:
            raise ValueError("Wrong S assignment")
        return r, []
    arm = attempt["treatment"]
    if start != attempt["start"] or path.parent.name != start + "_" + arm:
        raise ValueError("Wrong reader treatment")
    prior = get(path / "before.json")
    original = previous(root / c["id"] / start)
    expected = get(original / arm / "status.json")
    if sorted(x["reason"] for x in records(prior)) != sorted(
        x["reason"] for x in records(expected)
    ):
        raise ValueError("Store fidelity failed")
    active = {
        refmark((c["id"], clean(m["reason"]), [span(s) for s in m["sides"]])): m["reason"]
        for m in expected["proposed"]["entries"]
    }
    # A confirmed assertion may be absent from the proposed inventory.
    for m in attempt.get("prior", []):
        if m["reason"] not in active.values():
            active[refmark(m["reason"])] = m["reason"]
    observed = text_receipts(path, active)
    if r["ledger"]["submitted"] and not r["ledger"]["timed"]:
        for o in observed:
            o["before"] = None
    return r, observed


def run(root, dest, panel, partial=False, workers=3):
    by = {c["id"]: c for c in plan()}
    jobs = list((H if panel == "handoff" else S)(root, partial))
    tasks = []
    assignments = []
    for k, start, identical, paths in jobs:
        if len(paths) == 2:
            meta = [get(p / "request.json") for p in paths]
            assert len({r["head"] for r in meta}) == 1
            assert len({r["model"] for r in meta}) == 1
            if start != "join":
                assert len({r["prompt"] for r in meta}) == 1
        assignments.append(dict(id=k, start=start, identical=int(identical), attempts=len(paths)))
        tasks.extend((by[k], p, start, root, partial) for p in paths)
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda args: project_pair(*args), tasks))
    if partial:
        print("Graded", len(tasks), "reader sessions")
        return
    table(dest / f"{panel}-pairs.csv", assignments)
    table(dest / f"{panel}-sessions.csv", (x["ledger"] for x, _ in results))
    table(dest / f"{panel}-decisions.csv", (v for x, _ in results for v in x["decisions"]))
    lines(
        dest / f"{panel}-delivery.jsonl",
        (
            dict(
                id=x["ledger"]["id"],
                arm=x["ledger"]["arm"],
                routes=[f["deliveries"] for f in x["receipts"]],
                natural=observed,
            )
            for x, observed in results
        ),
    )
    lines(
        dest / f"{panel}-observations.jsonl",
        (
            dict(
                id=x["ledger"]["id"],
                arm=x["ledger"]["arm"],
                observations=x["verdict"]["observations"],
            )
            for x, _ in results
        ),
    )
    print("Independent opportunities", len(assignments), "actual sessions", len(results))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--panel", choices=["handoff", "joined"], required=True)
    p.add_argument("--dest", type=Path, default=ROOT / "paper")
    p.add_argument("--grade-only", action="store_true")
    a = p.parse_args()
    run(a.root.resolve(), a.dest, a.panel, a.grade_only)
