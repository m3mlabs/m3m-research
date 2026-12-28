"""Price agreed pairs against both silence and leaving outdated guidance in place."""

import argparse
import itertools
import math
from collections import Counter, defaultdict

from queue_frame import DOMAINS, FOLDERS, HA, TIMES, N
from queue_outcomes import ALL, BASIC, EMPTY, UNCHANGED
from ratification import rounded
from ticket_paths import emit_table
from verify import rows

TERMS = ("ok", "jobs", "anywrong", "ask", "read_in", "out", "writes", "retired")
REFERENCES = {"capture": [EMPTY], "upkeep": [EMPTY, UNCHANGED]}
SCENARIOS = list(itertools.product((0, 5, 25, 50, 100), (0, 1, 5), (50000, 200000)))


def contrasts():
    common = [*FOLDERS, "standard", "clarified", "uniform", ALL]
    for stage, options in REFERENCES.items():
        for ref in options:
            changes = common + (["renew"] if stage == "upkeep" else [])
            if ref == UNCHANGED:
                changes += [EMPTY]
            for change in changes:
                yield stage, ref, change


def units(r, field):
    # The uniform policy mixes three exact observations. Accumulate integer thirds.
    units3 = 3 * float(r[field])
    value = int(round(units3))
    assert abs(units3 - value) < 1e-4 and (r["policy"] == "uniform" or value % 3 == 0)
    return value


def state(actions):
    # A history can offer both an improvement to a pass and two different kinds of failure.
    pairs = {(a, b) for a, b in actions}
    assert pairs and pairs <= {(0, 0), (0, 1), (1, 0)}
    succeeds = len({a for a, b in pairs}) > 1
    danger = len({b for a, b in pairs}) > 1
    tied = {(0, 0), (0, 1)} <= pairs
    return dict(
        n=1,
        success_varies=int(succeeds),
        error_varies=int(danger),
        hidden_pair=int(tied),
        hidden_at_floor=int(tied and not succeeds),
        all_fail_no_error=int(pairs == {(0, 0)}),
        all_fail_error=int(pairs == {(0, 1)}),
        all_pass=int(pairs == {(1, 0)}),
        three_kinds=int(len(pairs) == 3),
    )


def tally(records):
    sums = defaultdict(Counter)
    choices = defaultdict(dict)
    seen = set()
    for r in records:
        stage, period, p, k, domain = (r[x] for x in ("stage", "regime", "policy", "id", "domain"))
        sig = (stage, period, p, k)
        assert sig not in seen
        seen.add(sig)
        assert domain in DOMAINS and stage in REFERENCES and period in TIMES
        if r.get("ok", "") == "":
            return None
        group = sums[stage, period, p, domain]
        group["n"] += 1
        group.update({m: units(r, m) for m in TERMS})
        if p in BASIC or p == UNCHANGED:
            choices[stage, period, k, domain][p] = (int(r["ok"]), int(r["anywrong"]))
    assert len(choices) == 4 * N
    variable = defaultdict(Counter)
    for (stage, period, _, domain), menu in choices.items():
        assert set(menu) == set(BASIC + ([UNCHANGED] if stage == "upkeep" else []))
        value = state(menu.values())
        for place in (domain, "all"):
            variable[stage, period, place].update(value)
    out = []
    for (stage, period, place), s in sorted(variable.items()):
        assert s["n"] == (N if place == "all" else N // 8)
        assert s["n"] == sum(
            s[k]
            for k in (
                "success_varies",
                "hidden_at_floor",
                "all_fail_no_error",
                "all_fail_error",
                "all_pass",
            )
        )
        assert s["hidden_pair"] == s["hidden_at_floor"] + s["three_kinds"]
        out.append(dict(stage=stage, regime=period, domain=place, **s))
    return sums, out


def changes(sums, stage, ref, choice):
    deltas = {}
    for t in TIMES:
        by = {}
        for area in DOMAINS:
            a, b = [sums[stage, t, p, area] for p in (ref, choice)]
            assert a["n"] == b["n"] == N // 8 and a["writes"] == 0 and a["ask"] == 0
            by[area] = {k: b[k] - a[k] for k in TERMS}
        total = {k: sum(d[k] for d in by.values()) for k in TERMS}
        deltas[t] = [dict(**total, n=N)] + [
            dict(**{k: total[k] - d[k] for k in TERMS}, n=N - N // 8) for d in by.values()
        ]
    return list(zip(deltas["complete"], deltas["partial"]))


def quote(a, b, q, penalty, value):
    assert 0 <= q <= 100 and a["n"] == b["n"]
    assert all(a[x] == b[x] for x in ("writes", "retired", "ask"))
    # All increments are per customer. Keep signed counts in thirds x hundredths.
    delta = {k: (100 - q) * a[k] + q * b[k] for k in TERMS}
    den = 300 * a["n"]
    reader = delta["read_in"] + 5 * delta["out"]
    reward = delta["ok"] - penalty * delta["anywrong"]
    left = value * reward - reader - delta["ask"]
    cost = delta["writes"]
    assert cost >= 0
    return dict(
        **{k: delta[k] / den for k in TERMS},
        reader=reader / den,
        reward=reward / den,
        budget=left / den,
        per_pair=left / cost if cost else None,
    )


def report(records):
    data = tally(records)
    if data is None:
        return [], []
    sums, variation = data
    schedule = []
    for stage, ref, change in contrasts():
        d = changes(sums, stage, ref, change)
        for q, penalty, value in SCENARIOS:
            raw, *folds = [quote(a, b, q, penalty, value) for a, b in d]
            assert len(folds) == 8
            row = dict(
                stage=stage,
                baseline=ref,
                policy=change,
                expiry_pct=q,
                penalty=penalty,
                completion=value,
                **raw,
            )
            for k in raw:
                values = [r[k] for r in folds if r[k] is not None]
                row[k + "_low"] = min(values, default=None)
                row[k + "_high"] = max(values, default=None)
                if k == "per_pair":
                    row["priced_folds"] = len(values)
                    continue
                assert len(values) == 8 and math.isclose(
                    math.fsum(values) / 8, raw[k], abs_tol=1e-8
                )
            schedule.append(rounded(row))
    assert len(schedule) == 24 * 30 and len(variation) == 36
    return schedule, variation


def test(full):
    assert state([(0, 0), (0, 1)])["hidden_at_floor"]
    assert state([(1, 0), (0, 0), (0, 1)])["hidden_pair"]
    assert not state([(1, 0), (0, 1)])["hidden_pair"]
    assert report(
        [dict(stage="upkeep", regime="partial", policy="standard", domain=DOMAINS[0], id="h000")]
    ) == ([], [])
    x = dict.fromkeys(TERMS, 0)
    x.update(n=2, writes=3, ask=1200, out=60)
    y = dict(x, ok=3, anywrong=-3, read_in=240)
    result = quote(x, y, 50, 1, 50000)
    assert result["reward"] == 0.5 and result["reader"] == 70 and result["budget"] == 24730
    assert result["per_pair"] == 49460 and quote(x, x, 0, 0, 50000)["budget"] == -250
    if not full:
        return
    from queue_frame import plans
    from queue_outcomes import results
    from queue_results import stub

    base, menu, _ = plans()
    _, d, answers = stub(base, menu)
    _, table = results(base, d, answers)
    prices, signals = report([rounded(r) for r in table])
    assert len(prices) == 720 and len(signals) == 36
    for row in prices:
        if row["stage"] == "capture" and row["policy"] == HA:
            assert (
                row["budget"] == row["expiry_pct"] * row["completion"] * (1 + row["penalty"]) / 100
            )
        if row["stage"] == "upkeep" and row["policy"] == EMPTY:
            assert row["per_pair"] is None and row["priced_folds"] == 0 and row["retired"] == 1
        if row["baseline"] == EMPTY and row["policy"] == "standard":
            assert row["budget"] == -201 and row["per_pair"] == -201
    # A constant binary reward can conceal a switch from a hold to a wrong release.
    for (_, _, display), r in answers.items():
        wrong = display in ("obsolete", "past")
        r.update(
            resolved=0,
            wrong=int(wrong),
            hold=int(not wrong),
            old=int(wrong),
            state="earlier" if wrong else "hold",
            status="program" if wrong else "hold",
        )
    _, table = results(base, d, answers)
    prices, signals = report(table)
    for r in signals:
        assert not r["success_varies"]
        assert r["hidden_at_floor"] == (r["n"] if r["stage"] == "upkeep" else 0)
    for r in prices:
        assert r["ok"] == 0 and r["anywrong"] == -int(r["baseline"] == UNCHANGED)
        if r["policy"] in (EMPTY, "renew"):
            assert r["budget"] == -r["completion"] * r["penalty"] * r["anywrong"]
    print("Checked all 720 simulated price comparisons and 36 signal summaries")


def main(write):
    ledger, marks = report(rows("queue-portfolios"))
    if not ledger:
        print("Incomplete allocation panel. No ancillary pricing.")
        return
    emit_table("review-price", ledger, write)
    emit_table("review-signal", marks, write)
    print(len(ledger), "budget rows,", len(marks), "outcome summaries")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    test(args.test)
    if not args.test:
        main(args.write)
