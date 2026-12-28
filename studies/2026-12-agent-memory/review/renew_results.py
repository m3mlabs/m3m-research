"""Audit actual choices, writes and remaining opportunities in replay order."""

import argparse
from collections import Counter

if __package__:
    from .move_sample import BINARY
    from .portfolios import emit, encode
    from .prediction import csv_text
    from .renew_plan import validate
    from .renew_terms import P, metrics, read
else:
    from move_sample import BINARY
    from portfolios import emit, encode
    from prediction import csv_text
    from renew_plan import validate
    from renew_terms import P, metrics, read

COST = {"": 0, "open": 0, "retire": 1, "confirm": 1, "replace": 2, "refused": 0, "unplanned": 0}


def collect():
    runs = iter(read(P / "renew-operations.jsonl"))
    fixed = iter(read(P / "upkeep-drift.jsonl"))
    for t, d, seq, plan, r in validate():
        n = t["n"]
        ok = r["status"] == "confirmed"
        start = next(fixed)
        assert start["n"] == n
        cli = {v["rev"]: v for v in start["checks"]}
        if ok:
            run = next(runs)
            assert run["n"] == n and run["reason"] == t["reason"] and run["cli"] == BINARY
            data = iter(run["history"])
        pending = updated = False
        for x in seq:
            j = x["index"]
            op = plan.get(j, {}).get("step", "")
            state = action = ""
            if ok and j:
                v = next(data)
                state = v["alert"]
                rev = d["events"][j - 1]["rev"]
                assert v["prior"] == pending and (v["rev"], v["index"]) == (rev, j)
                if not updated:
                    assert state == cli[rev].get("state", "")
                action = v["result"]
                assert COST[action] == v["writes"]
                if not state:
                    assert not action
                elif op.isdigit():
                    assert action in ("replace", "confirm", "refused")
                else:
                    assert action == (op or "unplanned")
            row = dict(
                n=n,
                project=t["project"],
                pos=x["pos"],
                index=j,
                kind=x["kind"],
                action=x["action"],
                old=x["drift"],
                old_new=x["fresh"],
                planned=op,
                status=state,
                actual=action,
                writes=COST[action],
                prior=int(pending),
                shown=int(bool(state)),
                trigger=int(bool(state) and not pending),
                again=int(bool(state) and not pending and updated),
            )
            if j:
                pending = bool(state) and not COST[action]
            updated = updated or bool(COST[action])
            row["unsettled"] = int(pending)
            yield row
        if ok:
            assert not list(data) and pending == run["pending"]
    assert not list(runs) and not list(fixed)


def summary(rows):
    last = {v["n"]: v for v in rows}
    methods = {k: metrics(rows, k) for k in ("old", "old_new", "shown", "trigger", "again")}
    assert methods["old"]["displays"] == 284 and methods["old_new"]["displays"] == 15
    return dict(
        methods=methods,
        events=len(rows),
        writes=sum(v["writes"] for v in rows),
        counts=Counter(v["actual"] for v in rows if v["shown"]),
        planned=sum(bool(v["planned"]) for v in rows),
        repeats=sum(bool(v["prior"]) and v["shown"] for v in rows),
        remaining=sorted(v["n"] for v in last.values() if v["unsettled"]),
        by_record={
            str(n): dict(
                old=sum(v["old"] for v in rows if v["n"] == n),
                shown=sum(v["shown"] for v in rows if v["n"] == n),
                new=sum(v["trigger"] for v in rows if v["n"] == n),
                writes=sum(v["writes"] for v in rows if v["n"] == n),
                status=last[n]["actual"],
            )
            for n in sorted(last)
            if any(v["old"] for v in rows if v["n"] == n)
        },
    )


def build(write):
    rows = list(collect())
    results = summary(rows)
    emit(P / "renew-actions.csv", csv_text(rows), write)
    emit(P / "renew-results.json", encode(results), write)
    print({k: v for k, v in results.items() if k != "by_record"})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    build(p.parse_args().write)
