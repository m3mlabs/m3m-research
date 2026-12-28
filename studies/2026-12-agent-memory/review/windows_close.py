"""Reproduce both original clock stops and the limits due to unavailable grades."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime

from verify import PAPER, load, records, rows

FIRST = {"replication": "2026-12-23T11:15:00+00:00", "continuity": "2026-12-23T11:35:00+00:00"}


def stages(name, plan, first, raw):
    primary = name == "continuity"
    arms = ("named", "routine") if primary else ("summary", "archive")
    maximum = 128 if primary else 642
    batch = defaultdict(list)
    for p in plan:
        batch["combined" if primary else p["transfer"]].append(p)
    assert len(plan) * 2 == first["n"] == maximum
    got = first["entries"]
    assert len(got) <= maximum and len(got) % 2 == 0
    assert first["cutoff"] == FIRST[name]
    if first["phase"] == "clock":
        assert len(got) < maximum and datetime.fromisoformat(
            first["sealed"]
        ) >= datetime.fromisoformat(FIRST[name])
    else:
        assert first["phase"] == "complete" and len(got) == maximum
    index = {(r["id"], int(r.get("copy", 0)), r["arm"]): r for r in raw}
    assert len(index) == len(raw)
    keys = [(p["id"], p.get("copy", 0), a) for p in plan for a in p["arms"]]
    assert len(set(keys)) == maximum and set(keys[: len(index)]) == index.keys()
    assert len(got) <= len(index)
    for i, receipt in enumerate(got):
        k = receipt["id"], receipt["copy"], receipt["arm"]
        assert k == keys[i]
        assert receipt["digest"] == index[k]["session_hash" if primary else "response"]

    def one(cases, available):
        reached = 0
        moves = Counter()
        lo = hi = 0
        for p in cases:
            cells = [(p["id"], p.get("copy", 0), a) for a in arms]
            values = [int(index[k]["resolved"]) if k in available else None for k in cells]
            for j, v in enumerate(values):
                if v is None:
                    lo -= j
                    hi += 1 - j
                else:
                    reached += 1
                    lo += (1 - 2 * j) * v
                    hi += (1 - 2 * j) * v
            if None not in values:
                moves[values[0] - values[1]] += 1
        n = sum(moves.values())
        out = dict(
            pairs=len(cases),
            assigned=2 * len(cases),
            delivered=reached,
            complete=n,
            single=reached - 2 * n,
            net=moves[1] - moves[-1],
            gains=moves[1],
            losses=moves[-1],
            lower=lo / len(cases),
            upper=hi / len(cases),
            mean=(moves[1] - moves[-1]) / n if n else None,
        )
        assert out["lower"] <= out["upper"]
        return out

    result = {}
    for label, live in (("original", keys[: len(got)]), ("final", keys[: len(index)])):
        group = {kind: one(ps, set(live)) for kind, ps in batch.items()}
        if not primary:
            u, v = group["restates"], group["adjacent"]
            group["gap_bounds"] = [u["lower"] - v["upper"], u["upper"] - v["lower"]]
        result[label] = dict(cells=len(live), groups=group)
    return result


def test():
    for name in FIRST:
        plan = records(name)
        arm = "named" if name == "continuity" else "summary"
        fake = [
            dict(
                id=p["id"],
                copy=p.get("copy", 0),
                arm=a,
                session_hash="test",
                response="test",
                resolved=int(a == arm),
            )
            for p in plan
            for a in p["arms"]
        ]
        first = dict(n=len(fake), sealed=FIRST[name], cutoff=FIRST[name], phase="clock", entries=[])
        for n in (0, 2, len(fake) - 2, len(fake)):
            first["entries"] = [
                dict(id=r["id"], arm=r["arm"], copy=r["copy"], digest="test") for r in fake[:n]
            ]
            first["phase"] = "complete" if n == len(fake) else "clock"
            for sample in (fake, fake[: min(n + 1, len(fake))]):
                out = stages(name, plan, first, sample)
                assert out["original"]["cells"] == n
                if not n:
                    assert all(
                        x["lower"] == -1 and x["upper"] == 1 and x["mean"] is None
                        for k, x in out["original"]["groups"].items()
                        if k != "gap_bounds"
                    )
                if len(sample) == len(fake):
                    assert all(
                        x["lower"] == x["upper"] == x["mean"] == 1
                        for k, x in out["final"]["groups"].items()
                        if k != "gap_bounds"
                    )
                    if name == "replication":
                        assert out["final"]["groups"]["gap_bounds"] == [0, 0]
    print("Checked empty, partial, one-sided and completed schedules")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--write", action="store_true")
    a.add_argument("--test", action="store_true")
    p = a.parse_args()
    if p.test:
        test()
        return
    out = {}
    for name in FIRST:
        first = load(name + "-first-window")
        raw = rows(name + ("-sessions" if name == "continuity" else "-repairs"))
        out[name] = stages(name, records(name), first, raw)
    path = PAPER / "clock-windows.json"
    text = json.dumps(out, sort_keys=True, indent=2) + "\n"
    if p.write and not path.exists():
        path.write_text(text, encoding="utf-8")
    assert path.read_text(encoding="utf-8") == text
    print(text)


if __name__ == "__main__":
    main()
