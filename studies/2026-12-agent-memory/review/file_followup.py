"""Verify repeated narrow queries and compare whole-file delivery for integration notes."""

import argparse
import json
from collections import Counter, defaultdict

if __package__:
    from .forecast import POLICIES, size
    from .portfolios import P, emit, encode, read
    from .prediction import csv_text, digest, fields, plan
else:
    from forecast import POLICIES, size
    from portfolios import P, emit, encode, read
    from prediction import csv_text, digest, fields, plan


def versions():
    raw = {r["project"]: r for r in read(P / "forecast-replay.jsonl")}
    updated = {r["project"]: r for r in read(P / "syntax-replay.jsonl")}
    assert len(raw) == 51 and len(updated) == 14 and updated.keys() <= raw.keys()
    a = {
        k
        for k, x in raw.items()
        if any(w["chosen"]["saved"] or w["first"]["saved"] for w in x["writers"])
    }
    assert len(a) == 8 and len(a | set(updated)) == 18
    return raw, updated, a


def schedules():
    old, extra, saved = versions()
    for mode, book, keep in [("original", old, saved), ("expanded", extra, extra)]:
        for name in sorted(keep):
            yield mode, name, book[name]


def compare(card, ref):
    assert card["project"] == ref["project"]
    assert card["writers"] == digest(json.dumps(ref["writers"], sort_keys=True))
    assert len(card["readers"]) == len(ref["readers"])
    for r, x in zip(card["readers"], ref["readers"]):
        assert r["id"] == x["id"] and r["commit"] == x["commit"]
        for policy in POLICIES:
            want = x[policy]["probes"]
            seen = r[policy]
            if not x[policy]["states"]:
                assert seen == [] and not any(p["lookup"] for p in want)
                continue
            assert len(want) == len(seen) == len(x["cells"])
            for src, test in zip(want, seen):
                assert src["lookup"] == test["region"], (
                    r["id"],
                    policy,
                    src["lookup"],
                    test["region"],
                )
                assert set(test["file"]) <= x[policy]["states"].keys()
                assert test["file"] == sorted(set(test["file"]))


def summarize(mode, policy, projects, labels, opps, paths, by_slot):
    seen = set()
    calls = {"region": [], "file": []}
    ledger = defaultdict(Counter)
    for project in projects:
        for row in project["readers"]:
            if row[policy]:
                seen.add(row["id"])
            for probe in row[policy]:
                for scope in calls:
                    n = 0
                    for slot in probe[scope]:
                        k, length = by_slot[slot]
                        ledger[row["id"], k][scope] += 1
                        n += length
                    calls[scope].append(n)
    assert (len(seen), len(calls["file"])) == ((124, 181) if mode == "original" else (252, 373))
    events = []
    for pair, counts in sorted(ledger.items()):
        case = labels.get(pair, {})
        kind = paths.get(pair, {}).get("assessment", "outside")
        if pair in opps:
            assert case["kind"] == kind
            assert int(case[policy + "_lookup"]) == int(bool(counts["region"]))
        events.append(
            dict(
                mode=mode,
                site=policy,
                id=pair[0],
                earlier=pair[1],
                kind=kind,
                region=counts["region"],
                file=counts["file"],
                keep=int(kind == "preserve"),
                strict=int(kind == "preserve" and int(case["strict"])),
                point=int(kind == "preserve" and int(case["point"])),
            )
        )
    out = dict(nonempty_jobs=len(seen), queries_per_scope=len(calls["file"]))
    for view in ("region", "file", "more", "lost"):
        cohort = [
            r
            for r in events
            if {
                "region": r["region"],
                "file": r["file"],
                "more": r["file"] and not r["region"],
                "lost": r["region"] and not r["file"],
            }[view]
        ]
        stats = dict(
            total=size([(r["id"], r["earlier"]) for r in cohort]),
            by_kind=Counter(r["kind"] for r in cohort),
        )
        for col in ("keep", "strict", "point"):
            stats[col] = size([(r["id"], r["earlier"]) for r in cohort if r[col]])
        if view in calls:
            stats.update(
                chars=sum(calls[view]),
                positive=sum(n > 0 for n in calls[view]),
                peak=max(calls[view]),
                appearances=sum(r[view] for r in cohort),
            )
        out[view] = stats
    return out, events


def check(write):
    raw = read(P / "file-pickup.jsonl")
    got = {(r["mode"], r["project"]): r for r in raw}
    assert len(got) == len(raw) == len(list(schedules())) == 22
    for mode, name, ref in schedules():
        compare(got[mode, name], ref)
    authors, paths, opps, _ = plan()
    texts = fields(read(P / "forecast-text.jsonl") + read(P / "syntax-text.jsonl"))
    lengths = fields(read(P / "file-lengths.jsonl"))
    assert lengths.keys() == texts.keys() and len(lengths) == 29
    slots = {}
    for k, x in lengths.items():
        t = texts[k]
        r = authors[k]
        assert x["sha"] == t["record_hash"] and x["chars"] > 12
        if t["text"]:
            message = f"Release {r['slot']} at {r['commit'][:11]}. " + t["text"]
            assert len(message) == x["chars"] and digest(message) == x["sha"]
        slots[r["slot"]] = (k, x["chars"])
    old, extra, original = versions()
    assert sum(len(x["readers"]) for x in old.values()) == 952
    data, results = [], {}
    histories = {k: got["original", k] for k in original}
    cases = {(r["id"], r["earlier"]): r for r in read(P / "forecast-cases.csv")}
    assert cases.keys() == opps.keys()
    for mode in ("original", "expanded"):
        if mode == "expanded":
            histories.update({k: got[mode, k] for k in extra})
            cases.update({(r["id"], r["earlier"]): r for r in read(P / "syntax-cases.csv")})
        for policy in POLICIES:
            summary, events = summarize(mode, policy, histories.values(), cases, opps, paths, slots)
            results[mode + "_" + policy] = summary
            data.extend(events)
            print(
                mode,
                policy,
                [
                    (
                        k,
                        summary[k]["total"]["pairs"],
                        summary[k]["strict"]["jobs"],
                        summary[k]["point"]["jobs"],
                    )
                    for k in ("region", "file", "lost")
                ],
            )
    emit(P / "file-scope.json", encode(results), write)
    emit(P / "file-scope.csv", csv_text(data), write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    check(p.parse_args().write)
