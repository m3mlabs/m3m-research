"""A family-wise sensitivity including five extra, overlapping follow-up estimates."""

import argparse
from collections import defaultdict
from statistics import fmean

from sensitivity import NUM, PANELS, bounds, panel
from ticket_paths import emit_table
from verify import load, rows

N = 21


def record(code, n, estimate, lo, hi):
    assert lo <= estimate <= hi
    return dict(
        contrast=code,
        n=n,
        complete=1,
        mean=round(estimate, 10),
        lower=round(lo, 10),
        upper=round(hi, 10),
        excludes_zero=int(lo > 0 or hi < 0),
    )


def unknown(code, n, extent):
    return dict(contrast=code, n=n, complete=0, lower=-extent, upper=extent)


def earlier(size=N):
    book = {r["comparison"]: r for r in rows("bounded")}
    assert len(book) == NUM == 16
    for name in PANELS:
        for fresh in panel(name, size):
            code = fresh["comparison"]
            r = book.pop(code)
            assert abs(float(r["mean"]) - fresh["mean"]) < 1e-9
            lo, hi = fresh["joint_lower"], fresh["joint_upper"]
            assert lo <= float(r["joint_lower"]) <= float(r["joint_upper"]) <= hi
            yield record(code, fresh["n"], fresh["mean"], lo, hi)
    assert not book


def paired(code, ds, n, check, size=N):
    if len(ds) < n:
        return unknown(code, n, 1)
    assert len(ds) == n and abs(fmean(ds) - check) < 1e-8
    return record(code, n, fmean(ds), *bounds(ds, 20 * size))


def duty(size=N):
    info = load("ownership-results")
    ledger = rows("ownership-jobs")
    grades = {(r["id"], r["arm"]): float(r["got_lookup"]) for r in ledger}
    frame = load("ownership")
    keys = [p["id"] for p in frame if all((p["id"], arm) in grades for arm in p["arms"])]
    assert len(keys) == info["histories"]
    for name, left, right in [("K1", "responsible", "routine"), ("K2", "named", "responsible")]:
        change = [grades[k, left] - grades[k, right] for k in keys]
        reported = info["contrasts"][left]["got_lookup"]["mean"] if len(change) > 1 else 0
        yield paired(name, change, 64, reported, size)


def repair(code, panel, a, b, n, estimate, size=N):
    ledger = rows(panel + "-sessions")
    scores = {(r["id"], r["arm"]): int(r["resolved"]) for r in ledger}
    ds = [
        scores[k, a] - scores[k, b]
        for k in sorted({r["id"] for r in ledger})
        if (k, a) in scores and (k, b) in scores
    ]
    return paired(code, ds, n, estimate, size)


def task_gap(samples, size=N):
    if len(samples) != 321 or any(r["delta"] in ("", None) for r in samples):
        return unknown("repeat", 107, 2)
    members = defaultdict(list)
    for r in samples:
        members[r["transfer"], r["id"]].append(int(r["delta"]))
    assert len(members) == 107 and all(len(v) == 3 for v in members.values())
    x, y = [
        [fmean(members[group, k]) for group, k in sorted(members) if group == name]
        for name in ("restates", "adjacent")
    ]
    assert (len(x), len(y)) == (45, 62)
    (xlo, xhi), (ylo, yhi) = [bounds(v, size * 40) for v in (x, y)]
    return record("repeat", 107, fmean(x) - fmean(y), xlo - yhi, xhi - ylo)


def tests():
    checks = list(earlier())
    assert len(checks) == 16
    print(
        "First sixteen, using all 21 slots:", [r["contrast"] for r in checks if r["excludes_zero"]]
    )
    sample = [
        dict(id=j, transfer=group, delta=v)
        for group, v, n in [("restates", 1, 45), ("adjacent", -1, 62)]
        for j in range(n)
        for _ in range(3)
    ]
    assert not task_gap(sample[:-1])["complete"]
    assert task_gap(sample)["mean"] == task_gap(sample)["upper"] == 2
    for r in sample:
        r["delta"] *= -1
    assert task_gap(sample)["mean"] == task_gap(sample)["lower"] == -2
    assert not paired("control", [1] * 63, 64, 1)["complete"]
    assert paired("control", [1 / 3] * 64, 64, 1 / 3)["complete"]


def initial(size=N):
    result = [*earlier(size), *duty(size)]
    c = load("continuity-results")
    m = load("ticket-results")
    x = c["all"]["resolved"]["mean"] if c["missing"] == 0 else None
    y = m["comparisons"]["summary_archive"].get("main", {}).get("mean")
    result.append(repair("K+", "continuity", "named", "routine", 64, x, size))
    result.append(repair("M", "tickets", "summary", "archive", 114, y, size))
    rpt = task_gap(rows("replication-pairs"), size)
    if rpt["complete"]:
        assert abs(rpt["mean"] - load("replication-results")["delta"]["estimate"]) < 1e-8
    result.append(rpt)
    assert len(result) == N == len({r["contrast"] for r in result})
    return result


def main(write):
    result = initial()
    emit_table("joint", result, write)
    print("Checked", len(result), "estimates")
    print("Excludes zero:", [r["contrast"] for r in result if r.get("excludes_zero")])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--test", action="store_true")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    if a.test:
        tests()
    else:
        main(a.write)
