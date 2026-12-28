"""Audit identical public inputs across every setting of the expiring decisions."""

import argparse
import csv
import json
from itertools import product
from statistics import mean

from .design import ROOT, plan
from .history import archive, briefing, digest, handoffs, reasons
from .judge import evaluate
from .policies import probes
from .score import get, table
from .workspace import materials


def worlds(c):
    hidden = [j for j, tier in enumerate(c["levels"]) if tier == "handover"]
    assert len(hidden) == 2 and c["lapse"]
    for pair in product((0, 1), repeat=2):
        bits = list(c["bits"])
        for j, value in zip(hidden, pair, strict=True):
            bits[j] = value
        yield hidden, pair, dict(c, bits=bits)


def reference(folder):
    check = {r["id"]: r["digest"] for r in get(folder / "controls.json")}
    results = []
    for c in plan():
        if not c["lapse"]:
            continue
        current = []
        kept = []
        for hidden, pair, world in worlds(c):
            visible = archive(world)
            seal = materials(world, visible, briefing(world, visible)[0])
            assert seal == check[c["id"]]
            assert probes(world) == probes(c)
            new = reasons(world, 1)
            full = handoffs(world, expire=False)
            assert len(set(full) - visible.keys()) == 4
            current.append(digest(new))
            kept.append(digest(full))
            for j in range(6):
                assert (new[j] == reasons(c, 1)[j]) == (c["bits"][j] == world["bits"][j])
        assert len(current) == len(set(current)) == len(set(kept)) == 4
        results.append(
            dict(
                id=c["id"],
                archive_sha=seal,
                proof_active="|".join(current),
                proof_approval="|".join(kept),
            )
        )
    assert len(results) == 64
    table(folder / "sealed-worlds.csv", results)
    print(len(results), "matched input quartets")


def compare(c, submitted):
    hits, joint = [], []
    actual, actual_joint, valid = None, None, None
    for indices, pair, world in worlds(c):
        score = evaluate(world, submitted)
        n = sum(score["correct"][j] for j in indices)
        hits.append(n / 2)
        joint.append(int(n == 2))
        if world == c:
            actual, actual_joint = hits[-1], joint[-1]
            valid = sum(score["policy"][j] is not None for j in indices)
    assert mean(hits) == valid / 4 and mean(joint) == int(valid == 2) / 4
    return dict(
        id=c["id"],
        plausible=valid,
        actual=actual,
        joint=actual_joint,
        uniform=mean(hits),
        uniform_joint=mean(joint),
    )


def grade(folder):
    behavior = {
        v["id"]: v["observations"]
        for line in (folder / "observations.jsonl").read_text().splitlines()
        if (v := json.loads(line))["arm"] == "archive"
    }
    sessions = {}
    with open(folder / "sessions.csv") as src:
        for s in csv.DictReader(src):
            if s["arm"] == "archive":
                sessions[s["id"]] = s["model"]
    assert len(behavior) == len(sessions) == 192
    rows = [
        dict(model=sessions[c["id"]], **compare(c, behavior[c["id"]])) for c in plan() if c["lapse"]
    ]
    table(folder / "worlds.csv", rows)
    print(len(rows), "archive submissions rescored")


def check():
    for c in plan():
        if not c["lapse"]:
            continue
        from .policies import FIELDS

        fields = FIELDS[c["domain"]]
        for bits in [c["bits"], [1 - j for j in c["bits"]]]:
            good = [
                {
                    "exact": True,
                    "mutation": False,
                    "wire": {f.key: v[b] for f, v, b in zip(fields, answers, bits, strict=True)},
                }
                for answers in probes(c)[1]
            ]
            result = compare(c, good)
            assert result["actual"] == int(bits == c["bits"]) and result["uniform"] == 0.5
            assert result["uniform_joint"] == 0.25
            del good[0]["wire"][fields[c["levels"].index("handover")].key]
            assert compare(c, good)["uniform"] == 0.25
            assert compare(c, [{}] * len(good))["uniform"] == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--score", action="store_true")
    args = parser.parse_args()
    if args.score:
        grade(ROOT / "paper")
    else:
        check()
        reference(ROOT / "paper")
