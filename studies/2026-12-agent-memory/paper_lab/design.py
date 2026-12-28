"""Freeze reader work before running clients. No result file is consulted."""

import json
from math import sqrt
from pathlib import Path
from random import Random

from scipy.stats import nct, t

ROOT = Path(__file__).resolve().parents[1]
SEED = 92160517
FAMILY_ALPHA = 0.05 / 3
PANELS = ("parcel", "catalog", "meter", "workshop", "payout", "venue", "fleet", "support")
MODELS = ("astra", "opus")
TIERS = ("live", "legacy", "handover")


def plan():
    order = Random(SEED)
    schedules = []
    # Each native configuration gets every domain in every block.
    # Each three-block packet contains one partially expiring archive.
    for block in range(12):
        phase = block % 3
        for i, model in enumerate(MODELS):
            positions = list(range(8))
            order.shuffle(positions)
            for idx in positions:
                serial = 16 * block + 8 * i + idx
                seed = SEED + 17 * serial
                x = Random(seed)
                levels = list(TIERS) * 2
                x.shuffle(levels)
                changed = [x.choice([j for j, k in enumerate(levels) if k == level]) for level in TIERS]
                bits = [x.randrange(2) for _ in levels]
                update = bool((block // 3 + idx + i) % 2)
                arms = ["archive", "current"] + (["old"] if update else [])
                order.shuffle(arms)
                schedules.append(
                    dict(
                        id=f"r{serial:03d}",
                        block=block,
                        model=model,
                        domain=PANELS[idx],
                        seed=seed,
                        lapse=phase == 2,
                        levels=levels,
                        changed=sorted(changed),
                        bits=bits,
                        arms=arms,
                    )
                )
    return schedules


def power(n, sd, gain):
    cv = t.ppf(1 - FAMILY_ALPHA / 2, n - 1)
    alt = gain * sqrt(n) / sd
    # Use symmetry. The direct lower tail returns NaN for a few large
    # noncentralities on the operator's scipy build.
    return float(nct.sf(cv, n - 1, alt) + nct.sf(cv, n - 1, -alt))


def manifest():
    cases = plan()
    stats = {}
    for key, n in [
        ("retained", sum(not c["lapse"] for c in cases)),
        ("expired", sum(c["lapse"] for c in cases)),
        ("changed", sum("old" in c["arms"] for c in cases)),
    ]:
        stats[key] = dict(
            n=n,
            power=[
                dict(sd=sd, delta=d, power=round(power(n, sd, d), 5))
                for sd in (0.2, 0.3, 0.4, 0.5)
                for d in (0.05, 0.1, 0.15, 0.2, 0.25)
            ],
        )
    return dict(seed=SEED, alpha=FAMILY_ALPHA, assumptions=stats, assignments=cases)


if __name__ == "__main__":
    path = ROOT / "paper" / "schedule.json"
    payload = json.dumps(manifest(), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    if path.exists():
        if path.read_text() != payload:
            raise ValueError("Changed plan")
    else:
        path.write_text(payload)
    print(len(plan()), sum(len(e["arms"]) for e in plan()))
