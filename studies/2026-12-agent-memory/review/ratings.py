"""Find sharp point-estimate bounds for rereading new writer explanations, with shared labels."""

import argparse
import itertools
import json
import random

from verify import PAPER, load, records, rows
from writers import ARMS, FRAME, active, index, interpret


def keep(table, value, cost):
    if value not in table or table[value] > cost:
        table[value] = cost


def choices(char, mutable, mode):
    if not mutable or mode == "observed":
        return [(char, 0)]
    if mode == "generous":
        return [("C" if char == "?" else char, 0)]
    if mode == "switch":
        return [(char, 0), ("?" if char == "C" else "C", 1)] if char in "C?" else [(char, 0)]
    assert mode == "all"
    # An O and an X have the same effect, likewise a ? and a dot.
    old = "X" if char == "O" else "." if char == "?" else char
    return [(new, int(old != new)) for new in "CX."]


def field_options(items, mode):
    # Bits 0,1 flag evidence returned to each arm. Bits 2,3 flag active contradictions.
    states = {0: 0}
    for char, mutable, present, returned in items:
        assert 1 <= present <= 3 and (returned & present) == returned
        step = {}
        for assigned, extra in choices(char, mutable, mode):
            mask = (present << 2) if assigned in "XO" else returned if assigned == "C" else 0
            for state, cost in states.items():
                keep(step, state | mask, cost + extra)
        states = step
    out = {}
    for state, cost in states.items():
        supported = state & ~(state >> 2)
        keep(out, ((supported >> 1) & 1) - (supported & 1), cost)
    return out


def combine(parts):
    possible = {0: 0}
    for unit, opts in parts:
        step = {}
        for value, minimum in opts.items():
            for total, cost in possible.items():
                keep(step, total + unit * value, cost + minimum)
        possible = step
    return possible


def job_options(fields, mode):
    assert len(fields) in (2, 3)
    return combine((6 // len(fields), field_options(items, mode)) for items in fields)


def original(costs):
    [observed] = [d for d, cost in costs.items() if cost == 0]
    return observed


def estimate(jobs):
    n = len(jobs)
    scale = 6 * n
    result = dict(n=n)
    for mode in ("observed", "generous", "switch", "all"):
        parts = [job_options(fields, mode) for fields in jobs]
        scores = combine((1, p) for p in parts)
        if mode == "observed":
            observed = original(scores)
        if mode in ("observed", "generous"):
            assert len(scores) == 1
            result[mode] = original(scores) / scale
            continue
        histories = combine((1, {d: int(c > 0) for d, c in p.items()}) for p in parts)
        assert scores.keys() == histories.keys()
        assert original(histories) == original(scores) == observed

        def crossing(values):
            return min((c for d, c in values.items() if d * observed <= 0), default=None)

        result[mode] = dict(
            lower=min(scores) / scale,
            upper=max(scores) / scale,
            labels_to_erase=crossing(scores),
            histories_to_erase=crossing(histories),
            labels=sum(
                mutable and (mode == "all" or char in "?C")
                for fields in jobs
                for items in fields
                for char, mutable, _, _ in items
            ),
        )
    assert (
        result["all"]["lower"]
        <= result["switch"]["lower"]
        <= result["generous"]
        <= result["switch"]["upper"]
        <= result["all"]["upper"]
    )
    return result


def collect():
    masks = interpret("ownership")
    claims = index(records("ownership-claims"))
    probes = index(records("ownership-probes"))
    scores = {(r["id"], r["arm"]): float(r["got_lookup"]) for r in rows("ownership-jobs")}
    complete = [
        (r["id"], r["start"])
        for r in load("ownership")
        if all((r["id"], r["start"], arm) in claims for arm in ARMS)
    ]
    owners = {}

    def inputs(job, start, pair):
        targets = (
            [j for j, level in enumerate(FRAME[job]["levels"]) if level == "handover"]
            if start == "capture"
            else sorted(FRAME[job]["changed"])
        )
        assert len(targets) == (2 if start == "capture" else 3)
        by_key = {}
        for bit, arm in zip((1, 2), pair):
            key = (job, start, arm)
            returned = set().union(*(p["lookup"] for p in probes[key]["probes"].values()))
            for mem, mask in active(job, claims[key]["claims"], masks):
                identity = mem["key"], mem["seed"] is None
                assert owners.setdefault(identity, job) == job
                status = by_key.setdefault(identity, [mask, 0, 0])
                assert status[0] == mask
                status[1] |= bit
                if mem["key"] in returned:
                    status[2] |= bit
        fields = [
            [(mask[j], change, both, seen) for (_, change), (mask, both, seen) in by_key.items()]
            for j in targets
        ]
        baseline, test = (scores[job, arm] for arm in pair)
        assert abs(original(job_options(fields, "observed")) / 6 - (test - baseline)) < 1e-8
        return fields

    out = {}
    for pair in zip(ARMS, ARMS[1:]):
        out[pair[1]] = {}
        for group in ("all", "capture", "upkeep"):
            jobs = [inputs(k, t, pair) for k, t in complete if t == group or group == "all"]
            if jobs:
                out[pair[1]][group] = estimate(jobs)
    return out


def test():
    # Exhaustive reference on small jobs uses literal per-arm truth conditions.
    rng = random.Random(34917)
    for _ in range(360):
        items = []
        for i in range(rng.randrange(6)):
            both = rng.randrange(1, 4)
            items.append(
                (rng.choice("COX?."), bool(rng.getrandbits(1)), both, both & rng.randrange(4))
            )
        for mode in ("observed", "generous", "switch", "all"):
            brute = {}
            for trial in itertools.product(*(choices(c, m, mode) for c, m, _, _ in items)):
                verdicts = []
                for bit in (1, 2):
                    present = [c for (c, _), (_, _, p, _) in zip(trial, items) if p & bit]
                    seen = [c for (c, _), (_, _, _, r) in zip(trial, items) if r & bit]
                    verdicts.append("C" in seen and not set(present).intersection("OX"))
                keep(brute, verdicts[1] - verdicts[0], sum(cost for _, cost in trial))
            assert brute == field_options(items, mode)
    # Perfectly shared receipts can never distinguish arms.
    assert field_options([("C", True, 3, 3)], "all") == {0: 0}
    assert field_options([("O", False, 2, 0), ("C", True, 2, 2)], "all") == {0: 0}
    # Equal job weight, different numbers of fields. A half point costs one field on capture.
    plus = [("C", True, 2, 2)]
    minus = [("?", True, 1, 1)]
    trial = estimate([[plus, plus], [minus, minus, minus]])
    assert trial["observed"] == 0.5 and trial["generous"] == 0
    assert trial["switch"]["labels_to_erase"] == 2
    assert trial["all"]["histories_to_erase"] == 1
    reverse = estimate([[[("C", True, 1, 1)]] * 2, [[("?", True, 2, 2)]] * 3])
    assert reverse["observed"] == -0.5 and reverse["generous"] == 0
    assert reverse["switch"]["labels_to_erase"] == 2
    assert reverse["all"]["histories_to_erase"] == 1
    unchanged = estimate([[plus, plus], [[("C", True, 1, 1)]] * 3])
    assert unchanged["all"]["histories_to_erase"] == unchanged["switch"]["labels_to_erase"] == 0
    fixed = estimate([[[("C", False, 1, 1)]] * 3])
    assert fixed["all"]["upper"] == -1 and fixed["all"]["labels_to_erase"] is None
    print("Checked 1,440 field recodings, shared keys, retained claims and crossing thresholds")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    test()
    if not args.test:
        output = collect()
        path = PAPER / "rating-sensitivity.json"
        rendered = json.dumps(output, indent=2, sort_keys=True) + "\n"
        if args.write and not path.exists():
            path.write_text(rendered)
        assert path.read_text() == rendered
        for arm, report in output.items():
            print(arm, report.get("all"))
