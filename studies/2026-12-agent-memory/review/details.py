"""Check mutant comparisons and compute the exact percent reference by integer arithmetic."""

import csv
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
CASES = {
    "s-knibbs__dataclasses-jsonschema-92": {"accepted", "shared", "unrelated"},
    "mpmath__mpmath-847": {"accepted", "attribute", "fixed"},
    "sympy__sympy-27510": {"accepted", "registered"},
}
D, M, S = CASES


def rows(file):
    with (BASE / file).open() as stream:
        return list(csv.DictReader(stream))


def percent(k):
    numerator = (2**79 + k) * 100 * 10**30
    denominator = 2**80
    scaled, left = divmod(numerator, denominator)
    assert left * 2 != denominator
    digits = str(scaled + int(left * 2 > denominator))
    return digits[:-30] + "." + digits[-30:] + "%"


def verify():
    jobs = {r["id"]: r for r in rows("results/replay.csv")}
    notes = {r["id"]: r for r in rows("paper/note-review.csv")}
    older = jobs[D[:-2] + "86"]
    assert older["landing"] == notes[D]["rev"]
    assert jobs[D]["issue_created"] < older["integrated"] < jobs[D]["opened"]
    dates = [
        r for r in rows("paper/field-priors.csv") if r["id"] == D and r["prior"] == older["id"]
    ]
    assert len(dates) == 1 and dates[0]["written"] == "1"
    points = {
        r["id"] for r in rows("paper/opportunity.csv") if r["point"] in {"open", "incremental"}
    }
    assert points == CASES.keys()
    data = rows("paper/detail-checks.csv")
    cases = {(r["id"], r["condition"]): r for r in data}
    assert set(cases) == {(k, v) for k, vs in CASES.items() for v in vs}
    assert len(cases) == len(data) == len({r["file_set"] for r in data}) == 8
    for (job, label), r in cases.items():
        assert r["source"] == jobs[job]["opening_base"]
        assert r["receipt_1"] == r["receipt_2"]
        assert all(
            re.fullmatch("[a-f0-9]{64}", r[key]) for key in ("receipt_1", "file_set", "result_hash")
        )
        failure = int(job == S and label == "registered")
        assert r["status"] == ("no_exact_flip" if failure else "reproduced")
        assert int(r["passed"]) + int(r["failed"]) == {S: 14, D: 28, M: 4}[job]
        assert int(r["failed"]) == int(r["lost_vs_accepted"]) == int(r["added_failures"]) == failure
        assert r["missing"] == r["lost"] == r["unexpected_missing"] == "0"
    with (BASE / "paper/detail-probes.jsonl").open() as stream:
        probes = {(r["id"], r["condition"]): r["probe"] for r in map(json.loads, stream)}
    assert probes.keys() == {k for k in cases if k[0] in (D, M)}
    reference = [percent(k) for k in range(1, 17)]
    for label in CASES[M]:
        r = cases[M, label]
        assert int(r["prior_lines"]) == 22
        for bits, values in zip((53, 160), probes[M, label]):
            assert len(values) == 16
            count = sum(a == b for a, b in zip(values, reference))
            assert (
                count
                == int(r[f"decimal_{bits}"])
                == (16 if bits == 160 and label != "fixed" else 0)
            )
        assert probes[M, label][0] == probes[M, "accepted"][0]
    assert probes[M, "accepted"] == probes[M, "attribute"]
    for label in CASES[D]:
        plain, conflict = probes[D, label]
        assert plain == {"kind": "Plain", "label": "user"}
        assert conflict == {
            "_discriminator_name": "user",
            "user" if label == "shared" else "kind": "Conflict",
        }
        r = cases[D, label]
        assert int(r["plain"]) == 1 and int(r["conflict"]) == int(label != "shared")
    print(
        "All three leads accounted for. Eight variants stable, probe payloads and precision verified."
    )


if __name__ == "__main__":
    verify()
