"""Locate the M105 diagnostic interruption and compare it to the selected requirement."""

import argparse
import json
from collections import Counter
from pathlib import PurePosixPath

from test_evidence import assess, label, symbols
from threads import check
from ticket_paths import ARMS, emit_table
from verify import records, rows


def audit():
    (case,) = [x for x in records("ticket-sites") if x.get("isolated")]
    target = case["isolated"]["name"]
    key = case["id"]
    item = next(r for r in records("test-evidence") if r["id"] == key)
    (base,) = [
        r for r in item["calibration"] if assess(item["roles"], r["before"], r["after"])["resolved"]
    ]
    roles = item["roles"]
    index = item["names"]
    assert roles[index.index(label(key, target))] == "T"
    controls = {"opening": [base["before"]], "integrated": [base["after"]]}
    patches = {}
    for entry in rows("ticket-repairs"):
        if entry["id"] == key:
            arm = entry["arm"]
            patches[arm] = entry["patch"]
            (pair,) = [
                r
                for r in item["submissions"]
                if r["patch"] == entry["patch"]
                and r["first"] == entry["test1"]
                and r["second"] == entry["test2"]
            ]
            controls[arm] = pair["trials"]
    order = ("opening", "integrated", *ARMS)
    raw = records("ticket-stop")
    opened = sorted(set(r["open"] for r in raw if r["open"] and not r["focus"]))
    jobs = [
        (name, i, el)
        for name in [None, *opened]
        for i, seq in enumerate((order, order[::-1]))
        for el in seq
    ]
    assert len(jobs) == len(raw)
    results = []
    counts = Counter()
    for r, (name, n, arm) in zip(raw, jobs):
        assert (key, name, n, arm, patches.get(arm)) == (
            r["id"],
            r["focus"],
            r["rep"],
            r["state"],
            r["patch"],
        )
        spans = r["timeline"]
        actual = [v[0] for v in spans]
        assert len(set(actual)) == len(actual) and all(0 <= t < len(index) for t in actual)
        ticks = [t for v in spans for t in v[1:]]
        assert ticks == sorted(ticks)
        assert all(
            len(entry) == 3 - (j == len(spans) - 1 and bool(r["open"]))
            for j, entry in enumerate(spans)
        )
        if name:
            assert "::" in name and not PurePosixPath(name).is_absolute()
            assert actual == [index.index(label(key, name))]
        out = r["grade"]
        if r["open"]:
            assert label(key, r["open"]) == index[actual[-1]]
            assert out["error"]
        states = symbols(out, len(index))
        if not out.get("error"):
            assert not r["open"] and set(actual) == {i for i, v in enumerate(states) if v != "-"}
        matched = not name and all(o == out for o in controls[arm])
        if not name:
            counts["unchanged"] += int(matched)
        if out.get("error"):
            counts["errors"] += 1
        if len(opened) == 1:
            idx = index.index(label(key, opened[0]))
            relevant = next((v for v in spans if v[0] == idx), None)
            latency = (
                round(relevant[2] - relevant[1], 4) if relevant and len(relevant) == 3 else None
            )
        else:
            latency = None
        results.append(
            dict(
                state=arm,
                rep=n,
                mode="alone" if name else "file",
                tests=len(actual),
                match=None if name else int(matched),
                target=states[roles.index("T")],
                interrupted=r["open"],
                exit=out.get("code", out.get("exit")),
                guard=states[idx] if len(opened) == 1 else None,
                cpu_for_check=latency,
                through_last_event=ticks[-1] if ticks else None,
            )
        )
    counts["total"] = len(raw)
    info = [
        dict(name=x, role=roles[index.index(label(key, x))], target=int(x == target))
        for x in opened
    ]
    return results, dict(**counts, stops=info, target=target)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    opts = p.parse_args()
    tab, out = audit()
    emit_table("ticket-stop", tab, opts.write)
    check("ticket-stop.json", json.dumps(out, indent=2, sort_keys=True) + "\n", opts.write)
    print(out)


if __name__ == "__main__":
    main()
