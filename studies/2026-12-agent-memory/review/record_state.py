"""Audit source replays independently and examine which targets survive a text filter."""

import argparse
import json
import re
from collections import Counter, defaultdict

from move_sample import BINARY
from neighbor_audit import register
from neighbor_plan import jobs, validate
from slate_checks import table
from slate_design import signature
from threads import check
from verify import records, rows

TYPES = ("kept", "moved", "changed", "ambiguous", "broken", "missing", "unavailable")


def endpoint(x):
    assert re.fullmatch("[a-f0-9]{64}", x["path"]) and re.fullmatch("[a-f0-9]{64}", x["basis"])
    assert type(x["different"]) is bool and type(x["candidate"]) is bool
    state = x["state"]
    assert min(x["files"], x["lines"]) >= 0
    if x["cause"] is not None:
        assert state == "unavailable" and isinstance(x["cause"], str)
    if state == "resolved":
        return "changed" if x["different"] else "kept"
    if state == "moved":
        return "changed" if x["different"] else "moved"
    assert state in TYPES and state not in ("kept", "changed") and not x["different"]
    return state


def dispositions(sides):
    counts = Counter(map(endpoint, sides))
    n = len(sides)
    intact = counts["kept"] + counts["moved"]
    found = intact + counts["changed"]
    both = sum(x["state"] == "moved" and x["different"] for x in sides)
    closed = int(n > 0 and intact == n)
    return dict(
        sites=n,
        **{t: counts[t] for t in TYPES},
        moved_changed=both,
        failed=n - found,
        has_failure=int(n > found),
        different=int(counts["changed"] > 0),
        moved_any=int(counts["moved"] + both > 0),
        any_text=int(intact > 0),
        whole=closed,
        here=int(closed and not counts["moved"]),
    )


def source_checks():
    states = iter(records("record-state"))
    log = {
        (r["project"], e["i"]): e["registration"]
        for r in records("neighbor-replay")
        if r["mode"] == "enriched"
        for e in r["events"]
        if "registration" in e
    }
    plans = iter(records("neighbor-plan"))
    for job in jobs():
        h, d, reads, _, _ = job
        name = h["project"]
        plan = next(plans)
        validate(plan, job)
        tasks = {r["task"]["i"]: r for r in plan["rows"]}
        ledger = defaultdict(list)
        for seq, t in sorted(reads.items()):
            ledger[t["old"]].append(seq)
        for seq, indices in sorted(ledger.items()):
            old = h["events"][seq][0]
            t = tasks[seq]
            row = next(states)
            assert row["binary"] == BINARY and row["inputs"] == signature(t)
            assert (row["project"], row["pos"], row["rev"]) == (name, seq, old)
            slot = row["registration"]
            assert slot == log[name, seq]
            stored = register(name, t, slot)
            first, *later = row["checks"]
            assert first["at"] == first["id"] == old
            assert Counter(x["path"] for x in first["sides"]) == Counter(
                d["paths"][i] for i, _, _ in stored
            )
            assert all(endpoint(x) == "kept" for x in first["sides"])
            assert len(indices) == len(later)
            for pos, after in zip(indices, later):
                assert pos > seq and after["id"] == h["events"][pos][0]
                assert after["at"] == h["events"][pos - 1][0]
                assert len(after["sides"]) == len(stored)
                for saved, current in zip(first["sides"], after["sides"]):
                    assert saved["path"] == current["path"] and saved["basis"] == current["basis"]
                yield name, old, after["id"], dispositions(after["sides"])
    assert not list(states) and not list(plans)


def cases():
    timeline = {key: (proj, old, d) for proj, old, key, d in source_checks()}
    source = {r["id"]: r for r in rows("file-routes")}
    seen = set()
    assert set(source) == set(timeline) and len(source) == 986
    for r in rows("neighbor-jobs"):
        uid = r["id"]
        mode = r["policy"]
        assert mode in ("forward", "enriched") and (uid, mode) not in seen
        seen.add((uid, mode))
        project, old, info = timeline[uid]
        assert (r["project"], r["source"]) == (project, old)
        accepted = int(r["saved"])
        assert accepted == int(bool(info["sites"]) and r["opted"] == "1")
        hit = int(r["all_hit"])
        assert hit <= accepted
        if hit:
            assert int(r["all_broken"]) == info["failed"] + info["moved"] + info["moved_changed"]
            assert int(r["all_drift"]) == info["changed"]
            assert int(r["all_unchanged"]) == info["here"]
        fate = source[uid]["fate"]
        assert int(r["used"]) == int(fate in ("S", "Q"))
        yield dict(
            project=project,
            id=uid,
            source=old,
            policy=mode,
            period=r["period"],
            days=int(r["days"]),
            shared=int(r["shared"]),
            fate=fate,
            used=int(r["used"]),
            git=int(r["git_git"]),
            opted=int(r["opted"]),
            saved=accepted,
            hit=hit,
            **(info if accepted else dispositions([])),
        )
    assert len(seen) == 1972


def inspect(group):
    items = list(group)
    numeric = list(dispositions([]))

    def review(selection):
        picked = [r for r in items if selection(r)]
        return dict(n=len(picked), **{k: sum(r[k] for r in picked) for k in numeric})

    out = dict(
        n=len(items),
        selected=sum(r["opted"] for r in items),
        filed=review(lambda r: r["saved"]),
        returned=review(lambda r: r["hit"]),
        missed=review(lambda r: r["saved"] and not r["hit"]),
    )
    for k in ("n", *numeric):
        assert out["filed"][k] == out["returned"][k] + out["missed"][k]
    return out


def results(trials):
    sets = {
        "all": lambda r: True,
        "used": lambda r: r["used"],
        "sustained": lambda r: r["fate"] == "S",
        "qualified": lambda r: r["fate"] == "Q",
        "outside": lambda r: r["project"] != "django/django",
        "separate": lambda r: not r["shared"],
        "old": lambda r: r["days"] >= 365,
        "past": lambda r: r["period"] == "past",
        "recent": lambda r: r["period"] == "recent",
    }
    return {
        arm: {
            key: {
                q: inspect(
                    r
                    for r in trials
                    if r["policy"] == arm and cond(r) and (q == "all" or not r["git"])
                )
                for q in ("all", "beyond")
            }
            for key, cond in sets.items()
        }
        for arm in ("forward", "enriched")
    }


def test():
    def fixture(state):
        return dict(
            path="0" * 64,
            basis="1" * 64,
            state="resolved" if state == "changed" else state,
            cause=None,
            different=state == "changed",
            candidate=False,
            lines=0,
            files=0,
        )

    for tests, want in (
        ([], (0, 0, 0)),
        (["resolved"], (1, 1, 1)),
        (["moved"], (1, 1, 0)),
        (["moved", "broken"], (1, 0, 0)),
        (["changed", "ambiguous"], (0, 0, 0)),
        (["resolved", "missing"], (1, 0, 0)),
        (["unavailable"], (0, 0, 0)),
    ):
        item = dispositions(list(map(fixture, tests)))
        assert (item["any_text"], item["whole"], item["here"]) == want
    moved = dispositions([dict(fixture("moved"), different=True)])
    assert moved["changed"] == moved["moved_any"] == moved["moved_changed"] == 1
    assert moved["failed"] == moved["moved"] == moved["any_text"] == 0


def main(write):
    test()
    entries = list(cases())
    table("record-sides", entries, write)
    summary = results(entries)
    check("record-filters.json", json.dumps(summary, sort_keys=True, indent=2) + "\n", write)
    for k, v in summary.items():
        for key in ("all", "sustained", "qualified"):
            t = v[key]["all"]["returned"]
            print(
                k,
                key,
                *[t[x] for x in ("n", "any_text", "whole", "here", "moved_any", "has_failure")],
            )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    main(cli.parse_args().write)
