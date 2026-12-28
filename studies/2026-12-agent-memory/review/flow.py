"""Independent accounting for the two natural handoffs, including unrun pairs."""

import argparse
import collections
import csv
import json
import statistics
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "paper"
LINKED = [("capture", "expired", "H1", "A2", 2), ("upkeep", "revised", "H2", "B", 3)]
CATS = ("identical", "no_unopposed_rule", "not_observed", "seen_wrong", "seen_correct")


def rows(name):
    with (P / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def by(name, *keys):
    obs = rows(name)
    index = {tuple(r[k] for k in keys): r for r in obs}
    assert len(index) == len(obs)
    return index


def paths(identical, unopposed, receipt, carry, bypass):
    if identical:
        assert receipt is None and carry is None and bypass is None and not unopposed
        return CATS[0]
    assert {carry, bypass, receipt} <= {0, 1}
    if not unopposed:
        return CATS[1]
    if not receipt:
        return CATS[2]
    return CATS[4 if carry else 3]


def stats(items):
    # The last two groups can only be observed on the same upstream treatment.
    scores = [r for r in items if r["carry"] is not None]
    heads = set(r["id"] for r in items)
    return dict(
        fields=len(items),
        histories=len(heads),
        played=len(scores),
        helped=sum(r["carry"] > r["bypass"] for r in scores),
        hurt=sum(r["carry"] < r["bypass"] for r in scores),
        tied=sum(r["carry"] == r["bypass"] for r in scores),
        baseline_errors=sum(1 - r["bypass"] for r in scores),
        carried_errors=sum(1 - r["carry"] for r in scores),
    )


def stage(mode, name, h, a, count):
    sessions = by("handoff-inventory", "id", "start")
    arms = by("handoff-pairs", "id", "start")
    fields = by("handoff-fields", "id", "start", "field")
    seen = by("handoff-seen", "id", "start", "field")
    behavior = by("handoff-decisions", "id", "arm", "order")
    control = by("sessions", "id", "arm")
    contrasts = by("contracts-effects", "id", "question")
    measures = by("handoff-effects", "id", "question")
    players = by("handoff-sessions", "id", "arm")
    sample = []
    cross = []
    sums = collections.Counter()
    frame = []
    for (k, start), w in sessions.items():
        if mode != start:
            continue
        identical = int(w["identical"])
        assert (
            int(arms[k, start]["identical"]) == identical
            and int(measures[k, h]["identical"]) == identical
        )
        if not identical:
            assert int(arms[k, start]["attempts"]) == 2
        for j in map(str, range(6)):
            key = (k, start, j)
            r = fields[key]
            if not int(r[name]):
                continue
            z = seen.get(key)
            assert identical == int(z is None)
            receipt = carry = bypass = None
            if z:
                left = behavior[k, start + "_carry", j]
                right = behavior[k, start + "_bypass", j]
                receipt = int(z["current_seen"])
                carry = int(left["correct"])
                bypass = int(right["correct"])
                assert int(z["carry"]) == carry and int(z["bypass"]) == bypass
                for label, step in [("carry", left), ("bypass", right)]:
                    if step["old"] != step["latest"] and step["observed"] == step["old"]:
                        sums[label + "_old_behavior"] += 1
            path = paths(identical, int(r["unopposed"]), receipt, carry, bypass)
            sample.append(dict(id=k, field=j, stage=path, carry=carry, bypass=bypass))
            for label in (
                "current",
                "unopposed",
                "obsolete",
                "invalid",
                "incomplete",
                "conflict",
                "survives",
                "cited",
                "anchored",
                "exporter",
                "new_text",
            ):
                sums[label] += int(r[label])
            sums["current_seen"] += int(receipt or 0)
            if z:
                sums["obsolete_seen"] += int(z["obsolete_seen"])
                sums["any_current"] += int(z["current_any"])
        group = [r for r in sample if r["id"] == k]
        assert len(group) == count
        actual = stats(group)
        delta = (actual["helped"] - actual["hurt"]) / count
        assert abs(delta - float(measures[k, h]["delta"])) < 1e-8
        frame.append(
            dict(
                id=k,
                delta=delta,
                stage=[r["stage"] for r in group],
                changed=int(w["changed"]),
                possible=1 - identical,
            )
        )
        if (
            (k, a) in contrasts
            and control[k, "current"]["model"] == "opus"
            and w["model"] == "opus"
        ):
            if identical or all(
                players[k, start + "_" + cond]["model"] == "opus" for cond in ("carry", "bypass")
            ):
                cross.append(dict(id=k, seeded=float(contrasts[k, a]["delta"]), ordinary=delta))
    assert len(frame) == 64 and len(sample) == 64 * count
    total = stats(sample)
    spread = {phase: stats([q for q in sample if q["stage"] == phase]) for phase in CATS}
    nested = {
        phase: stats([q for q in sample if q["stage"] in CATS[i:]]) for i, phase in enumerate(CATS)
    }
    assert total == nested["identical"]
    assert nested["not_observed"]["fields"] == sums["unopposed"]
    effect = statistics.fmean(r["delta"] for r in frame)
    limit = statistics.fmean(r["possible"] for r in frame)
    assert -limit <= effect <= limit
    comparison = dict(
        n=len(cross),
        seeded=statistics.fmean(r["seeded"] for r in cross) if cross else None,
        ordinary=statistics.fmean(r["ordinary"] for r in cross) if cross else None,
        history=cross,
    )
    return dict(
        outcome=h,
        n=64,
        all=total,
        exits=spread,
        sequence=dict(
            possible=nested[CATS[1]],
            saved=nested[CATS[2]],
            received=nested[CATS[3]],
            correct=nested[CATS[4]],
        ),
        claims=dict(sums),
        observed_effect=effect,
        possible=limit,
        evident_changes=sum(r["changed"] for r in frame),
        scenario_all=nested[CATS[2]]["baseline_errors"] / len(sample),
        scenario_seen=nested[CATS[3]]["baseline_errors"] / len(sample),
        matched=comparison,
        histories=frame,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    opt = p.parse_args()
    results = {t[0]: stage(*t) for t in LINKED}
    dest = P / "flow.json"
    if opt.write and not dest.exists():
        dest.write_text(json.dumps(results, sort_keys=True, indent=2, allow_nan=False) + "\n")
    assert json.loads(dest.read_text()) == results
    for mode, v in results.items():
        print(
            mode,
            v["all"],
            "steps",
            [e["fields"] for e in v["sequence"].values()],
            "matched cases",
            v["matched"]["n"],
        )
