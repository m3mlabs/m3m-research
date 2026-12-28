"""Sensitivity to owner response and whole-customer updates, using public receipts."""

import argparse
import collections
import csv
import io
import itertools
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1] / "paper"
SIZES = {
    "contracts": {
        "A1": 128,
        "A2": 64,
        "B": 96,
        **{
            f"{archive}_{pair}": 64 if archive == "full" else 32
            for archive in ("full", "gap")
            for pair in ("old_archive", "current_archive", "current_old")
        },
    },
    "handoff": {"H1": 64, "H2": 64},
    "joined": {"S": 64},
    "inline": {"C": 64},
}


def rows(name):
    with (PAPER / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def emit(stem, items, save):
    items = list(items)
    assert items and len(set(tuple(r.keys()) for r in items)) == 1
    s = io.StringIO()
    tab = csv.DictWriter(s, fieldnames=list(items[0]), lineterminator="\n")
    tab.writeheader()
    tab.writerows(items)
    path = PAPER / (stem + ".csv")
    data = s.getvalue().encode("utf-8")
    if save:
        path.write_bytes(data)
    else:
        assert path.read_bytes() == data, path
    print(stem, len(items), "verified rows")


def key(r):
    return r["id"], r["arm"]


def ledger(panel):
    prefix = "" if panel == "contracts" else panel + "-"
    sessions = rows(prefix + "sessions")
    fields = collections.defaultdict(list)
    answers = rows(panel + "-answers")
    for f in rows(prefix + "decisions"):
        fields[key(f)].append(f)
    sessions_by_key = {key(r): r for r in sessions}
    assert len(answers) == len(sessions) == len(fields) == len(sessions_by_key)
    out = {}
    for a in answers:
        path = key(a)
        state = sessions_by_key[path]
        decisions = fields[path]
        assert len(decisions) == 6 and path not in out
        assert a["session_hash"] == state["session_hash"]
        assert a["category"] in ("Q", "W", "P", "N", "E")
        assert a["resolved"] == state["resolved"]
        assert a["changed"] == state["submitted"]
        other = [r for r in decisions if r["observed"] == str(1 - int(r["latest"]))]
        old = [r for r in other if r["observed"] == r["old"]]
        revised = [r for r in decisions if r["old"] != r["latest"]]
        assert len(revised) == 3
        assert (len(other), len(old)) == (int(a["wrong"]), int(a["obsolete"]))
        assert sum(int(r["expired"]) for r in other) == int(a["expired_wrong"])
        # Twenty times reference cost. All intermediate sums remain integers.
        cost20 = sum(
            int(state[k]) * w
            for k, w in (("input", 20), ("read", 2), ("write", 25), ("output", 100))
        )
        out[path] = dict(a, cost20=cost20, revised=sum(int(r["correct"]) for r in revised))
    assert out.keys() == sessions_by_key.keys() == fields.keys()
    return out


def crossing(a, b):
    if a != b and min(a, b) <= 0 <= max(a, b):
        return abs(a) / abs(a - b)
    return None


def risks(r, categories):
    solved = int(r["resolved"])
    ask = int(r["category"] in categories)
    result = dict(
        solved=solved,
        asked=ask,
        resolved_ask=ask * solved,
        rescue=ask * (1 - solved),
        empty=int(r["category"] == "E"),
        silent=int(r["category"] == "N"),
    )
    for kind in ("wrong", "obsolete", "expired_wrong"):
        any_bad = int(int(r[kind]) > 0)
        assert not (solved and any_bad)
        result[kind] = any_bad
        result[kind + "_silent"] = any_bad * result["silent"]
    return result


def help_scenario(n, d, t, c):
    assert n > 0 and 0 <= t <= n and 0 <= c <= n
    assert -n <= d - c <= d <= d + t <= n
    return dict(
        unattended=d / n,
        all_help=(d + t - c) / n,
        crossing=crossing(d, d + t - c),
        worst=(d - c) / n,
        best=(d + t) / n,
    )


def response(panel, sessions, groups):
    for name, n in SIZES[panel].items():
        cases = groups[name]
        arms = {(r["treatment"], r["comparator"]) for r in cases}
        assert len(arms) == 1
        a, b = arms.pop()
        for cats in ["Q", "QW"]:
            arm_stats = [collections.Counter(), collections.Counter()]
            seen = 0
            for r in cases:
                paths = [(r["id"], v) for v in (a, b)]
                if int(r["identical"]):
                    assert panel == "handoff" and not any(p in sessions for p in paths)
                    continue
                seen += 1
                for counters, path in zip(arm_stats, paths):
                    counters.update(risks(sessions[path], cats))
            x, y = arm_stats
            d = x["solved"] - y["solved"]
            record = dict(question=name, treatment=a, comparator=b, categories=cats, n=n, seen=seen)
            # Give zero observed counts, with zero denominator, if both arms went unrun.
            names = list(
                risks(dict(resolved=0, category="E", wrong=0, obsolete=0, expired_wrong=0), cats)
            )
            for code, cnt in zip("tc", arm_stats):
                record.update({code + "_" + k: cnt[k] for k in names})
            yield dict(**record, **help_scenario(n, d, x["rescue"], y["rescue"]))


def envelope(pairs):
    """Exact extremes for adopting the second option on k of n units."""
    n = len(pairs)
    assert n
    initial = sum(x for x, y in pairs)
    final = sum(y for x, y in pairs)
    assert isinstance(initial, int) and isinstance(final, int)
    gains = sorted(y - x for x, y in pairs)
    low = high = initial
    for k in range(n + 1):
        if k:
            low += gains[k - 1]
            high += gains[-k]
        num = initial * (n - k) + final * k
        assert low * n <= num <= high * n
        yield k, initial, final, low, high, num
    assert low == high == final


def maintenance(sessions, groups):
    metrics = [
        ("revised", 3, lambda r: r["revised"]),
        ("complete", 1, lambda r: int(r["resolved"])),
        ("avoid_quiet_old", 1, lambda r: -risks(r, "Q")["obsolete_silent"]),
    ]
    for loss in (0, 50000, 200000):
        metrics.append(
            (
                "margin_" + str(loss),
                20,
                lambda r, loss=loss: 20 * loss * int(r["resolved"]) - r["cost20"],
            )
        )
    for cohort in ["full", "gap"]:
        ids = sorted(j["id"] for j in groups[cohort + "_old_archive"])
        n = len(ids)
        assert set(ids) == {j["id"] for j in groups[cohort + "_current_archive"]}
        for label, unit, score in metrics:
            pairs = []
            for k in ids:
                a, b, c = [score(sessions[k, arm]) for arm in ("old", "current", "archive")]
                pairs.append((a - c, b - c))
            for k, initial, final, low, high, raw in envelope(pairs):
                total = n * unit
                yield dict(
                    archive=cohort,
                    measure=label,
                    n=n,
                    count=k,
                    fraction=k / n,
                    old=initial / total,
                    current=final / total,
                    crossing=crossing(initial, final),
                    minimum=low / total,
                    mean=raw / (n * total),
                    maximum=high / total,
                )


def study(panel, write):
    sessions = ledger(panel)
    groups = collections.defaultdict(list)
    for r in rows(panel + "-effects"):
        groups[r["question"]].append(r)
    assert {k: len(v) for k, v in groups.items()} == SIZES[panel]
    assert all(len({r["id"] for r in v}) == len(v) for v in groups.values())
    emit(panel + "-rescue", response(panel, sessions, groups), write)
    if panel == "contracts":
        emit("refresh", maintenance(sessions, groups), write)


def test():
    cases = [(0, 1, 2), (-3, 3, 0), (1, 0, 3), (2, 0, 0), (-2, 1, 0)]
    for d, t, c in cases:
        v = help_scenario(5, d, t, c)
        vals = [(d + a - b) / 5 for a in range(t + 1) for b in range(c + 1)]
        assert v["worst"] == min(vals) and v["best"] == max(vals)
        assert v["unattended"] == vals[0] and v["all_help"] == vals[-1]
    assert crossing(-1, 3) == 0.25 and crossing(3, -1) == 0.75
    assert crossing(-2, -1) is None and crossing(0, 0) is None
    pairs = [(3, -1), (-5, 1), (1, 2), (-1, 0), (0, 1), (-5, -3)]
    for k, start, end, lo, hi, raw in envelope(pairs):
        vals = [
            sum(pair[int(j in group)] for j, pair in enumerate(pairs))
            for group in itertools.combinations(range(len(pairs)), k)
        ]
        assert lo == min(vals) and hi == max(vals)
        assert len(vals) * raw == sum(vals) * len(pairs)
    print("Owner response and maintenance arithmetic verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--only", choices=list(SIZES), nargs="+")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    test()
    if not args.test:
        for chosen in args.only or SIZES:
            study(chosen, args.write)
