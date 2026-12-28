"""Describe a mechanical release decision separately from correct implementation."""

import argparse
import hashlib
import json
from statistics import fmean

if __package__:
    from .verify import PAPER, infer, load, records, rows
else:
    from verify import PAPER, infer, load, records, rows

ARMS = ("archive", "old", "current")


def kg(row):
    return row["id"], row["arm"]


def source_check():
    original = {kg(r): r for r in rows("original-checks")}
    test_runner = PAPER.parent / "paper_lab" / "release_check.py"
    fingerprint = hashlib.sha256(test_runner.read_bytes()).hexdigest()
    assert {r["runner"] for r in original.values()} == {fingerprint}
    controls = rows("original-controls")
    assert len(controls) == 24 and len({(r["domain"], r["test"]) for r in controls}) == 24
    assert all(int(r["preview"]) and int(r["wire"]) == (r["test"] != "stub") for r in controls)
    tests = {}
    actual = rows("sessions")
    replies = {kg(r): r["category"] for r in rows("contracts-answers")}
    observations = {kg(r): r["observations"] for r in records("observations")}
    domains = load("behavior-key")["fields"]
    assert len(original) == len(observations) == len(actual) == len(replies) == 480
    cells = {}
    for r in actual:
        k = kg(r)
        score = original[k]
        assert tests.setdefault(r["id"], score["test_hash"]) == score["test_hash"]
        assert all(score[f] == score["repeat_" + f] for f in ("wire", "preview"))
        public = int(score["preview"]) and int(score["wire"])
        types = {item["key"]: type(item["results"][0][0]) for item in domains[r["domain"]]}
        strict = int(r["form"]) and all(
            {j: type(v) for j, v in trial["wire"].items()} == types for trial in observations[k]
        )
        points = sum(
            int(r[j]) * v for j, v in zip(["input", "read", "write", "output"], [1, 0.1, 1.25, 5])
        )
        cells[k] = dict(
            public=public,
            strict=int(strict and public),
            category=replies[k],
            correct=int(r["resolved"]),
            lapse=int(r["lapse"]),
            model=r["model"],
            domain=r["domain"],
            cost=points,
        )
    return cells


def status(item, gate, hold):
    if not item[gate] or item["category"] in hold:
        return "blocked"
    return "good" if item["correct"] else "wrong"


def entry(arm, ids, cells, gate, hold):
    observed = [cells[id_, arm] for id_ in ids]
    states = [status(v, gate, hold) for v in observed]
    return dict(
        n=len(states),
        **{f: states.count(f) for f in ("blocked", "good", "wrong")},
        cost=fmean(v["cost"] for v in observed),
    )


def risk(group, cells, gate, hold):
    counts = {arm: entry(arm, group, cells, gate, hold) for arm in ARMS}
    contrasts = {}
    for a, b in (("old", "archive"), ("current", "archive"), ("current", "old")):
        diffs = [
            int(status(cells[x, a], gate, hold) == "wrong")
            - int(status(cells[x, b], gate, hold) == "wrong")
            for x in group
        ]
        bundles = [cells[x, a]["domain"] for x in group]
        drop = [fmean(s for s, t in zip(diffs, bundles) if t != d) for d in sorted(set(bundles))]
        delta = infer(diffs, 0.05)
        c, d = counts[a], counts[b]
        extra = c["cost"] - d["cost"]
        block = (c["blocked"] - d["blocked"]) / len(group)
        cutoff = -extra / delta["mean"] if block and abs(block + delta["mean"]) < 1e-8 else None
        contrasts[a + "-" + b] = dict(
            **delta, drop=[min(drop), max(drop)], cost=extra, blocked=block, excess_loss=cutoff
        )
    old = counts["old"]["wrong"]
    current = counts["current"]["wrong"]
    control = counts["archive"]["wrong"]
    switch = sorted(
        int(status(cells[x, "current"], gate, hold) == "wrong")
        - int(status(cells[x, "old"], gate, hold) == "wrong")
        for x in group
    )
    crossing = None if current == old else (control - old) / (current - old)
    mins = [old + sum(switch[:n]) for n in range(len(group) + 1)]
    maxs = [old + sum(switch[::-1][:n]) for n in range(len(group) + 1)]
    assert mins[-1] == maxs[-1] == current
    return dict(
        counts=counts,
        contrasts=contrasts,
        minimum=mins,
        maximum=maxs,
        crossing=crossing if crossing is not None and 0 <= crossing <= 1 else None,
    )


def compute():
    cells = source_check()
    out = {}
    for gate in ("public", "strict"):
        for hold in ("", "Q", "QW", "QWP"):
            for expire in [0, 1]:
                ids = sorted(
                    x for x, a in cells if a == "archive" and cells[x, a]["lapse"] == expire
                )
                triples = sorted(x for x in ids if (x, "old") in cells)
                assert len(ids) == 2 * len(triples) == (64 if expire else 128)
                key = f"{gate}_{hold or 'none'}_{expire}"
                out[key] = dict(
                    archive=entry("archive", ids, cells, gate, hold),
                    current=entry("current", ids, cells, gate, hold),
                    triples=risk(triples, cells, gate, hold),
                )
    return out


def consistent(left, right):
    if isinstance(left, dict):
        assert set(left) == set(right)
        for k in left:
            consistent(left[k], right[k])
    elif isinstance(left, list):
        assert len(left) == len(right)
        for x, y in zip(left, right):
            consistent(x, y)
    elif isinstance(left, float):
        assert abs(left - right) < 1e-7
    else:
        assert left == right


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    estimates = compute()
    if a.write:
        (PAPER / "release-results.json").write_text(
            json.dumps(estimates, indent=2, sort_keys=True) + "\n", encoding="utf8"
        )
    consistent(estimates, load("release-results"))
    for k, t in estimates.items():
        if k.endswith("_1") or "_none_" in k:
            trio = t["triples"]
            print(
                k,
                "wrong / correct",
                *[(s["wrong"], s["good"]) for s in trio["counts"].values()],
                "equal at",
                trio["crossing"],
            )
